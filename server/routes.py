###############################################################################
#  服务器路由 — 统一异常处理的 API 路由
###############################################################################

import json
import asyncio
import ipaddress
import secrets
from aiohttp import web

from utils.logger import logger
from utils.request_timing import log_timing, new_timing
from server.comment_events import normalize_fixture_event
from server.speech_ownership import speech_ownership


# ─── 路由工具函数 ──────────────────────────────────────────────────────────

def json_ok(data=None):
    """返回成功 JSON 响应"""
    body = {"code": 0, "msg": "ok"}
    if data is not None:
        body["data"] = data
    return web.Response(
        content_type="application/json",
        text=json.dumps(body),
    )


def json_error(msg: str, code: int = -1):
    """返回错误 JSON 响应"""
    return web.Response(
        content_type="application/json",
        text=json.dumps({"code": code, "msg": str(msg)}),
    )


from server.session_manager import session_manager
from server.avatar_routes import setup_avatar_routes


COMMENT_CONTROL_ACTIONS = {
    "pause_intake",
    "resume_intake",
    "pause_processing",
    "resume_processing",
    "cancel_waiting",
    "stop_speaking",
}

def get_session(request, sessionid: str):
    """从 app 中获取 session 实例"""
    return session_manager.get_session(sessionid)


def _comment_error(status, message, queue_status=None):
    body = {"code": status, "msg": message}
    if queue_status:
        body["data"] = {"status": queue_status}
    return web.json_response(body, status=status)


def _comment_access_error(request):
    """New comment endpoints are loopback-only unless a shared token is set."""
    token = request.app.get("comment_api_token", "")
    if token:
        supplied = request.headers.get("Authorization", "")
        if not secrets.compare_digest(supplied.encode("utf-8"), ("Bearer " + token).encode("utf-8")):
            return _comment_error(401, "comment API authentication required")
    else:
        try:
            if not ipaddress.ip_address(request.remote or "").is_loopback:
                return _comment_error(403, "configure comment API token for network clients")
        except ValueError:
            return _comment_error(403, "configure comment API token for network clients")
    return None


def _comment_owns_avatar(request, sessionid):
    manager = request.app.get("comment_queue_manager")
    return manager is not None and manager.has_pending(sessionid)


# ─── 路由处理函数 ──────────────────────────────────────────────────────────

async def human(request):
    """文本输入（echo/chat 模式），支持 voice/emotion 参数"""
    timing = new_timing()
    ownership = None
    manual_request_id = None
    try:
        params: dict = await request.json()

        sessionid: str = params.get('sessionid', '')
        avatar_session = get_session(request, sessionid)
        if avatar_session is None:
            return json_error("session not found")

        if _comment_owns_avatar(request, sessionid):
            return _comment_error(409, "comment queue owns this avatar", "busy")

        if params.get('interrupt'):
            speech_ownership(avatar_session).cancel_pending()
            avatar_session.flush_talk()

        datainfo = {'_timing': timing}
        log_timing(datainfo, 'request_received')
        if params.get('tts'):  # tts 参数透传（voice, emotion 等）
            datainfo['tts'] = params.get('tts')

        if params['type'] == 'echo':
            ownership = speech_ownership(avatar_session)
            manual_request_id = timing['request_id']
            datainfo.update(ownership.begin(manual_request_id))
            avatar_session.put_msg_txt(params['text'], datainfo)
            if not params['text']:
                ownership.finish(manual_request_id)
        elif params['type'] == 'chat':
            llm_response = request.app.get("llm_response")
            if llm_response:
                ownership = speech_ownership(avatar_session)
                manual_request_id = timing['request_id']
                datainfo.update(ownership.begin(manual_request_id))
                future = asyncio.get_event_loop().run_in_executor(
                    None, llm_response, params['text'], avatar_session, datainfo
                )
                def manual_done(result):
                    if result.cancelled() or result.exception() is not None:
                        ownership.fail(manual_request_id)
                        logger.error('manual executor failed request_id=%s', manual_request_id)
                future.add_done_callback(manual_done)

        if params['type'] in ('echo', 'chat'):
            return json_ok({'request_id': timing['request_id']})
        return json_ok()
    except Exception as e:
        if ownership is not None and manual_request_id is not None:
            ownership.fail(manual_request_id)
        logger.exception('human route exception:')
        return json_error(str(e))


async def api_comment(request):
    """Accept one validated external comment for an active avatar session."""
    access_error = _comment_access_error(request)
    if access_error is not None:
        return access_error
    transport = getattr(request.app.get('opt'), 'transport', 'webrtc')
    if transport not in {'webrtc', 'rtcpush'}:
        return _comment_error(409, 'comment input requires WebRTC or RTCPush transport', 'unsupported')
    if request.content_length is not None and request.content_length > 8192:
        return web.json_response(
            {"code": 413, "msg": "comment payload must be at most 8192 bytes"}, status=413
        )
    try:
        raw = bytearray()
        async for chunk in request.content.iter_chunked(4096):
            raw.extend(chunk)
            if len(raw) > 8192:
                return _comment_error(413, "comment payload must be at most 8192 bytes")
        payload = json.loads(raw)
    except (ValueError, UnicodeError, ConnectionError, RecursionError):
        return web.json_response(
            {"code": 400, "msg": "valid JSON object required"}, status=400
        )
    if not isinstance(payload, dict):
        return web.json_response(
            {"code": 400, "msg": "JSON object required"}, status=400
        )
    manager = request.app.get("comment_queue_manager")
    if manager is None:
        return web.json_response(
            {"code": 503, "msg": "comment queue unavailable"}, status=503
        )
    if "event" in payload:
        if set(payload) != {"sessionid", "event"}:
            return _comment_error(400, "wrapper must contain only sessionid and event")
        try:
            payload = normalize_fixture_event(payload["event"], payload["sessionid"])
        except ValueError as exc:
            return _comment_error(400, str(exc))
    valid, normalized, validation_error = manager.validate_payload(payload)
    if not valid:
        return web.json_response(
            {"code": 400, "msg": "invalid", "error": validation_error}, status=400
        )
    sessionid = normalized["sessionid"]
    avatar_session = get_session(request, sessionid)
    if avatar_session is None:
        return web.json_response(
            {"code": 404, "msg": "session not found"}, status=404
        )
    manual_reason = speech_ownership(avatar_session).pending_reason()
    if manual_reason:
        return _comment_error(409, manual_reason, 'busy')
    if not manager.register_session(sessionid, avatar_session):
        return _comment_error(503, "comment queue unavailable", "unavailable")
    if not manager.has_pending(sessionid):
        speaking = getattr(avatar_session, "is_speaking", None)
        if speaking is not None and speaking():
            return _comment_error(409, "avatar is speaking outside comment queue", "busy")
    result = manager.submit(normalized)
    status = result["status"]
    http_status = {
        "accepted": 202,
        "duplicate": 200,
        "full": 429,
        "invalid": 400,
        "paused": 409,
    }.get(status, 500)
    data = {"status": status}
    for field in ("request_id",):
        if field in result:
            data[field] = result[field]
    record = result.get("record")
    if record:
        data["comment_id"] = record["comment_id"]
        data["record_status"] = record["status"]
    if "error" in result:
        data["error"] = result["error"]
    return web.json_response(
        {"code": 0 if http_status < 400 else http_status, "msg": "ok" if http_status < 400 else status, "data": data},
        status=http_status,
    )


async def api_comment_status(request):
    """Return lifecycle status without echoing the submitted comment text."""
    access_error = _comment_access_error(request)
    if access_error is not None:
        return access_error
    sessionid = request.query.get("sessionid", "").strip()
    if not sessionid:
        return web.json_response({"code": 400, "msg": "sessionid is required"}, status=400)
    if get_session(request, sessionid) is None:
        return web.json_response({"code": 404, "msg": "session not found"}, status=404)
    manager = request.app.get("comment_queue_manager")
    if manager is None:
        return web.json_response({"code": 503, "msg": "comment queue unavailable"}, status=503)
    request_id = request.match_info.get("request_id", "")
    record = manager.get_by_request_id(sessionid, request_id)
    if record is None:
        return web.json_response({"code": 404, "msg": "comment request not found"}, status=404)
    data = {"request_id": request_id, "comment_id": record["comment_id"], "status": record["status"]}
    if "error" in record:
        data["error"] = record["error"]
    for field in ("answer", "product_ids", "agent_status"):
        if field in record:
            data[field] = record[field]
    return web.json_response({"code": 0, "msg": "ok", "data": data})


async def api_comment_queue(request):
    """Return a bounded snapshot for one live avatar session."""
    access_error = _comment_access_error(request)
    if access_error is not None:
        return access_error
    sessionid = request.query.get("sessionid", "").strip()
    if not sessionid:
        return web.json_response({"code": 400, "msg": "sessionid is required"}, status=400)
    if len(sessionid) > 128:
        return web.json_response({"code": 400, "msg": "sessionid is too long"}, status=400)
    avatar_session = get_session(request, sessionid)
    if avatar_session is None:
        return web.json_response({"code": 404, "msg": "session not found"}, status=404)
    manager = request.app.get("comment_queue_manager")
    if manager is None:
        return web.json_response({"code": 503, "msg": "comment queue unavailable"}, status=503)
    if not manager.register_session(sessionid, avatar_session):
        return _comment_error(503, "comment queue unavailable", "unavailable")
    snapshot = manager.snapshot(sessionid)
    if snapshot is None:
        return web.json_response({"code": 404, "msg": "comment queue not found"}, status=404)
    return web.json_response({"code": 0, "msg": "ok", "data": snapshot})


async def api_comment_control(request):
    """Apply one authenticated control to an active comment queue."""
    access_error = _comment_access_error(request)
    if access_error is not None:
        return access_error
    if request.content_length is not None and request.content_length > 8192:
        return _comment_error(413, "comment control payload must be at most 8192 bytes")
    try:
        raw = bytearray()
        async for chunk in request.content.iter_chunked(4096):
            raw.extend(chunk)
            if len(raw) > 8192:
                return _comment_error(413, "comment control payload must be at most 8192 bytes")
        payload = json.loads(raw)
    except (ValueError, UnicodeError, ConnectionError, RecursionError):
        return _comment_error(400, "valid JSON object required")
    if not isinstance(payload, dict):
        return _comment_error(400, "JSON object required")
    if set(payload) not in ({"sessionid", "action"}, {"sessionid", "action", "request_id"}):
        return _comment_error(400, "control payload has invalid fields")
    sessionid = payload.get("sessionid")
    action = payload.get("action")
    request_id = payload.get("request_id")
    if not isinstance(sessionid, str) or not isinstance(action, str):
        return _comment_error(400, "sessionid and action must be strings")
    sessionid = sessionid.strip()
    action = action.strip()
    if not sessionid or len(sessionid) > 128:
        return _comment_error(400, "sessionid is invalid")
    if action not in COMMENT_CONTROL_ACTIONS:
        return _comment_error(400, "invalid_action")
    if "request_id" in payload and action not in {"cancel_waiting", "stop_speaking"}:
        return _comment_error(400, "request_id is only valid for targeted controls")
    if "request_id" in payload:
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 128:
            return _comment_error(400, "request_id is invalid")
        request_id = request_id.strip()

    avatar_session = get_session(request, sessionid)
    if avatar_session is None:
        return web.json_response({"code": 404, "msg": "session not found"}, status=404)
    manager = request.app.get("comment_queue_manager")
    if manager is None:
        return web.json_response({"code": 503, "msg": "comment queue unavailable"}, status=503)
    if not manager.register_session(sessionid, avatar_session):
        return _comment_error(503, "comment queue unavailable", "unavailable")

    result = manager.apply_control(sessionid, action, request_id)
    if result.get("status") != "error":
        return web.json_response({"code": 0, "msg": "ok", "data": result})
    error = result.get("error", "control_failed")
    http_status = {
        "invalid_action": 400,
        "request_id_required": 400,
        "session_not_found": 404,
        "request_not_found": 404,
        "request_not_waiting": 409,
        "request_not_active": 409,
    }.get(error, 400)
    return web.json_response(
        {"code": http_status, "msg": error, "data": result}, status=http_status
    )


async def interrupt_talk(request):
    """打断当前说话"""
    try:
        params = await request.json()
        sessionid = params.get('sessionid', '')
        avatar_session = get_session(request, sessionid)
        if avatar_session is None:
            return json_error("session not found")
        if _comment_owns_avatar(request, sessionid):
            return _comment_error(409, "comment queue owns this avatar", "busy")
        speech_ownership(avatar_session).cancel_pending()
        avatar_session.flush_talk()
        return json_ok()
    except Exception as e:
        logger.exception('interrupt_talk exception:')
        return json_error(str(e))


async def humanaudio(request):
    """上传音频文件"""
    ownership = None
    manual_request_id = None
    try:
        form = await request.post()
        sessionid = str(form.get('sessionid', ''))
        fileobj = form["file"]
        filebytes = fileobj.file.read()

        datainfo = {}

        avatar_session = get_session(request, sessionid)
        if avatar_session is None:
            return json_error("session not found")
        if _comment_owns_avatar(request, sessionid):
            return _comment_error(409, "comment queue owns this avatar", "busy")
        ownership = speech_ownership(avatar_session)
        manual_request_id = new_timing()['request_id']
        datainfo.update(ownership.begin(manual_request_id))
        avatar_session.put_audio_file(filebytes, datainfo)
        return json_ok()
    except Exception as e:
        if ownership is not None and manual_request_id is not None:
            ownership.fail(manual_request_id)
        logger.exception('humanaudio exception:')
        return json_error(str(e))


async def set_audiotype(request):
    """设置自定义状态（动作编排）"""
    try:
        params = await request.json()
        sessionid = params.get('sessionid', '')
        avatar_session = get_session(request, sessionid)
        if avatar_session is None:
            return json_error("session not found")
        if _comment_owns_avatar(request, sessionid):
            return _comment_error(409, "comment queue owns this avatar", "busy")
        avatar_session.set_custom_state(params['audiotype'])
        if params['audiotype'] not in (0, 1):
            speech_ownership(avatar_session).mark_untracked_manual()
        return json_ok()
    except Exception as e:
        logger.exception('set_audiotype exception:')
        return json_error(str(e))


async def record(request):
    """录制控制"""
    try:
        params = await request.json()
        sessionid = params.get('sessionid', '')
        avatar_session = get_session(request, sessionid)
        if avatar_session is None:
            return json_error("session not found")
        if params['type'] == 'start_record':
            avatar_session.start_recording()
        elif params['type'] == 'end_record':
            avatar_session.stop_recording()
        return json_ok()
    except Exception as e:
        logger.exception('record exception:')
        return json_error(str(e))


async def is_speaking(request):
    """查询是否正在说话"""
    params = await request.json()
    sessionid = params.get('sessionid', '')
    avatar_session = get_session(request, sessionid)
    if avatar_session is None:
        return json_error("session not found")
    return json_ok(data=avatar_session.is_speaking())

async def sse_handler(request):
    """SSE 事件流，推送服务器状态更新到客户端"""
    sessionid = request.query.get('sessionid', '')
    avatar_session = session_manager.get_session(sessionid)
    if avatar_session is None:
        return json_error("session not found")

    response = web.StreamResponse(
        status=200,
        reason='OK',
        headers={
            'Content-Type': 'text/event-stream',
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'Access-Control-Allow-Origin': '*',
        }
    )
    await response.prepare(request)

    import queue
    msgqueue = queue.Queue()
    avatar_session.add_msgqueue(msgqueue)

    try:
        while True:
            try:
                msg = msgqueue.get_nowait()
                await response.write(f"data: {msg}\n\n".encode('utf-8'))
            except queue.Empty:
                await asyncio.sleep(0.01)
    except (asyncio.CancelledError, ConnectionResetError):
        logger.info('SSE connection closed for session: %s', sessionid)
    finally:
        if msgqueue in avatar_session.msgqueues:
            avatar_session.msgqueues.remove(msgqueue)

    return response


async def admin_config(request):
    """Admin: 获取全局配置参数"""
    try:
        opt = request.app.get("opt")
        if opt:
            return json_ok(data={"config": vars(opt)})
        return json_error("Config not found")
    except Exception as e:
        logger.exception('admin_config exception:')
        return json_error(str(e))


async def admin_sessions(request):
    """Admin: 获取活跃的会话及其配置"""
    try:
        sessions_info = []
        for sid, avatar_session in session_manager.sessions.items():
            if avatar_session:
                s_opt = getattr(avatar_session, 'opt', None)
                s_data = {
                    "sessionid": sid,
                    "speaking": avatar_session.is_speaking() if hasattr(avatar_session, 'is_speaking') else False,
                    "recording": getattr(avatar_session, 'recording', False),
                }
                if s_opt:
                    s_data.update({
                        "model": getattr(s_opt, "model", ""),
                        "avatar_id": getattr(s_opt, "avatar_id", ""),
                        "REF_FILE": getattr(s_opt, "REF_FILE", ""),
                        "transport": getattr(s_opt, "transport", ""),
                        "batch_size": getattr(s_opt, "batch_size", 0),
                        "customopt": getattr(s_opt, "customopt", []),
                    })
                sessions_info.append(s_data)
        return json_ok(data={"sessions": sessions_info})
    except Exception as e:
        logger.exception('admin_sessions exception:')
        return json_error(str(e))


# ─── 路由注册 ──────────────────────────────────────────────────────────────

async def index(request):
    """默认首页重定向"""
    opt = request.app.get("opt")
    pagename = 'index.html'
    if opt and opt.transport == 'rtmp':
        pagename = 'rtmpapi.html'
    elif opt and opt.transport == 'rtcpush':
        pagename = 'rtcpushapi.html'
    raise web.HTTPFound(f'/{pagename}')


def setup_routes(app):
    """注册所有路由到 aiohttp app"""
    app.router.add_get("/", index)
    app.router.add_post("/human", human)
    app.router.add_post("/api/comments", api_comment)
    app.router.add_get("/api/comments/{request_id}", api_comment_status)
    app.router.add_get("/api/comment-queue", api_comment_queue)
    app.router.add_post("/api/comment-controls", api_comment_control)
    app.router.add_post("/humanaudio", humanaudio)
    app.router.add_post("/set_audiotype", set_audiotype)
    app.router.add_post("/record", record)
    app.router.add_post("/interrupt_talk", interrupt_talk)
    app.router.add_post("/is_speaking", is_speaking)
    app.router.add_get("/api/admin/config", admin_config)
    app.router.add_get("/api/admin/sessions", admin_sessions)
    app.router.add_get('/sse', sse_handler)

    # ── Local ASR endpoint (SenseVoice/FunASR) ── Issue #604 ──
    try:
        from server.asr_server import asr_websocket_handler, is_funasr_available
        if is_funasr_available():
            app.router.add_get("/api/asr", asr_websocket_handler)
            logger.info("[ASR] Local SenseVoice ASR endpoint enabled at /api/asr")
        else:
            logger.info("[ASR] funasr not installed — local ASR endpoint disabled "
                        "(pip install funasr modelscope)")
    except Exception as e:
        logger.warning(f"[ASR] Failed to register ASR endpoint: {e}")

    # 注册 avatar 生成相关的路由
    setup_avatar_routes(app)

    app.router.add_static('/', path='web')
