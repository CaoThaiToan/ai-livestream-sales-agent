import time
from typing import TYPE_CHECKING

from agent.service import answer_question_with_trace
from agent.trace import retain_acceptance_receipt
from utils.logger import logger
from utils.request_timing import log_timing, new_timing

if TYPE_CHECKING:
    from avatars.base_avatar import BaseAvatar


def llm_response(message, avatar_session: 'BaseAvatar', datainfo: dict = None):
    datainfo = datainfo if datainfo is not None else {}
    start = time.perf_counter()
    session_id = str(getattr(avatar_session, 'sessionid', 'livestream'))
    cancel_event = datainfo.get('_cancel_event')

    def is_cancelled():
        return cancel_event is not None and cancel_event.is_set()

    error_callback = datainfo.get('_on_speech_error')
    manual_error_callback = datainfo.get('_on_manual_speech_error')
    agent_response_callback = datainfo.get('_on_agent_response')

    def report_error(reason, callback):
        if callable(callback) and not is_cancelled():
            try:
                callback(reason)
            except Exception:
                logger.warning('Sales agent speech error callback failed')

    if is_cancelled():
        return

    try:
        log_timing(datainfo, 'agent_start')
        timing = datainfo.get('_timing') or new_timing()
        origin_reference = {key: datainfo[source] for key, source in (
            ('source', '_comment_source'), ('comment_id', '_comment_id'),
            ('live_id', '_comment_live_id'), ('capture_reference', '_capture_reference'))
            if isinstance(datainfo.get(source), str)}
        response, _trace = answer_question_with_trace(
            session_id, message, request_id=timing['request_id'],
            origin_reference=origin_reference or None,
        )
        # Opt-in private capture occurs before callbacks/TTS; never attach raw trace
        # or receipt fields to speech metadata or public comment records.
        retain_acceptance_receipt(_trace)
        answer = response.get('answer', '').strip()
        status = response.get('status', 'error')
        product_ids = response.get('product_ids', [])
        log_timing(datainfo, 'agent_error' if status == 'error' else 'agent_done',
                   time.perf_counter() - start)

        logger.info(
            "Sales agent status=%s product_ids=%s elapsed=%.3fs",
            status,
            product_ids,
            time.perf_counter() - start,
        )

        if is_cancelled():
            logger.info('Sales agent output cancelled for closed avatar session')
            return
        if callable(agent_response_callback):
            agent_response_callback(answer, product_ids, status)
            if is_cancelled():
                return
        if callable(error_callback) and (status == 'error' or not answer):
            report_error('agent error' if status == 'error' else 'empty agent answer', error_callback)
            return
        if answer:
            if getattr(avatar_session, 'gestures', None) is not None:
                from avatars.gestures import select_gesture
                choose = getattr(avatar_session.gestures, 'select', select_gesture)
                datainfo = dict(datainfo, _gesture=choose(message, answer, status))
            avatar_session.put_msg_txt(answer, datainfo)
        else:
            report_error('empty agent answer', manual_error_callback)
    except Exception:
        log_timing(datainfo, 'agent_error', time.perf_counter() - start)
        logger.error('Sales agent response failed')
        if callable(error_callback):
            report_error('agent exception', error_callback)
        elif not is_cancelled():
            try:
                avatar_session.put_msg_txt(
                    'Dạ hệ thống đang gặp trục trặc, bạn vui lòng thử lại sau ạ.',
                    datainfo,
                )
            except Exception:
                report_error('agent exception', manual_error_callback)
                raise
