###############################################################################
#  Copyright (C) 2024 LiveTalking@lipku https://github.com/lipku/LiveTalking
#  email: lipku@foxmail.com
# 
#  Licensed under the Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  You may obtain a copy of the License at
#  
#       http://www.apache.org/licenses/LICENSE-2.0
# 
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.
###############################################################################

# server.py
from flask import Flask, render_template,send_from_directory,request, jsonify
#from flask_sockets import Sockets
import base64
import json
#import gevent
#from gevent import pywsgi
#from geventwebsocket.handler import WebSocketHandler
import re
import os
import secrets
import signal
import webbrowser
import numpy as np
from threading import Thread,Event
#import multiprocessing
import torch.multiprocessing as mp

from aiohttp import web
import aiohttp
import aiohttp_cors
from aiortc import RTCPeerConnection, RTCSessionDescription,RTCIceServer,RTCConfiguration
from aiortc.rtcrtpsender import RTCRtpSender
from server.webrtc import HumanPlayer
from avatars.base_avatar import BaseAvatar
from llm import llm_response
import registry
from server.routes import setup_routes, studio_access_error
from server.rtc_manager import RTCManager
from server.session_manager import session_manager
from server.comment_queue import CommentQueueManager

import argparse
import random
import shutil
import asyncio
import torch
from io import BytesIO
from typing import Dict
from utils.logger import logger
import copy
import gc
from dotenv import load_dotenv


app = Flask(__name__)
#sockets = Sockets(app)
opt = None
model = None
global_avatars = {} # avatar_id: payload
        

def randN(N)->int:
    '''生成长度为 N的随机数 '''
    min = pow(10, N - 1)
    max = pow(10, N)
    return random.randint(min, max - 1)

def build_avatar_session(sessionid:str, params:dict)->BaseAvatar:
    opt_this = copy.deepcopy(opt)
    opt_this.sessionid = sessionid

    avatar_id = params.get('avatar',opt.avatar_id) 
    opt_this.avatar_id = avatar_id
    opt_this.voice_speed = params.get('voice_speed', 1.0)
    if os.getenv('KOL_STUDIO') == '1':
        opt_this.edge_fallback = params.get('edge_fallback') is True
    ref_audio = params.get('refaudio','') #音色
    ref_text = params.get('reftext','')
    if (avatar_id and avatar_id != opt.avatar_id):
        # Avoid reloading if already cached globally
        if avatar_id not in global_avatars:
            global_avatars[avatar_id] = load_avatar(avatar_id)
        avatar_this = global_avatars[avatar_id]
    else:
        # Default avatar loaded at startup
        avatar_this = global_avatars.get(opt.avatar_id)
    if ref_audio: #请求参数配置了参考音频
        opt_this.REF_FILE = ref_audio
        opt_this.REF_TEXT = ref_text
    custom_config=params.get('custom_config','') #动作编排配置
    if custom_config:
        opt_this.customopt = json.loads(custom_config)

    avatar_session = registry.create("avatar", opt.model, opt=opt_this, model=model, avatar=avatar_this)
    return avatar_session

async def offer(request):
    if request.app.get('studio_origin'):
        access_error = studio_access_error(request)
        if access_error is not None:
            return access_error
    return await request.app['rtc_manager'].handle_offer(request)

async def whep(request):
    return await request.app['rtc_manager'].handle_whep(request)

async def on_shutdown(app):
    collector = app.get('studio_collector')
    if collector is not None:
        try:
            await collector.close()
        except Exception:
            logger.exception('Studio collector shutdown failed')
    comment_queue_manager = app.get("comment_queue_manager")
    if comment_queue_manager is not None:
        comment_queue_manager.close()
    await app['rtc_manager'].shutdown()

async def download_record(request):
    sessionid = request.match_info.get('sessionid')
    if not sessionid:
        return web.Response(status=400, text="sessionid is required")
    
    record_file = os.path.join('data', 'record', f"{sessionid}.mp4")
    
    if os.path.exists(record_file):
        return web.FileResponse(record_file)
    else:
        return web.Response(status=404, text="Record not found")


def main():
    global opt, model,load_avatar
    # 解析命令行参数
    from config import parse_args
    opt = parse_args()

    # ─── 加载 avatar 插件（触发 @register 注册）──────────────────────
    _avatar_modules = {
        'musetalk':   'avatars.musetalk_avatar',
        'wav2lip':    'avatars.wav2lip_avatar',
        'ultralight': 'avatars.ultralight_avatar',
    }
    import importlib
    avatar_mod = importlib.import_module(_avatar_modules[opt.model])
    load_model = avatar_mod.load_model
    load_avatar = avatar_mod.load_avatar
    warm_up = avatar_mod.warm_up
    logger.info(opt)

    if opt.model == 'musetalk':
        model = load_model()
        global_avatars[opt.avatar_id] = load_avatar(opt.avatar_id) 
        warm_up(opt.batch_size,model)      
    elif opt.model == 'wav2lip':
        model = load_model("./models/wav2lip.pth")
        global_avatars[opt.avatar_id] = load_avatar(opt.avatar_id)
        warm_up(opt.batch_size,model,256)
    elif opt.model == 'ultralight':
        model = load_model(opt)
        global_avatars[opt.avatar_id] = load_avatar(opt.avatar_id)
        warm_up(opt.batch_size,global_avatars[opt.avatar_id],160)

    # init rtc manager
    session_manager.set_max_session(opt.max_session)
    session_manager.init_builder(build_avatar_session)
    rtc_manager = RTCManager(opt)

    # 虚拟摄像头或 RTMP 模式：启动后台渲染线程
    if opt.transport == 'virtualcam' or opt.transport == 'rtmp':
        thread_quit = Event()
        params = {}
        # session 0 for virtualcam
        session_manager.add_session('0', build_avatar_session('0', params))
        rendthrd = Thread(target=session_manager.get_session('0').render, args=(thread_quit,))
        rendthrd.start()
        if opt.transport == 'virtualcam':
            logger.info("[VirtualCam] Virtual camera output enabled - digital human will be rendered to virtual camera")

    try:
        run_server(create_app(opt, rtc_manager))
    finally:
        if opt.transport in ('virtualcam', 'rtmp'):
            thread_quit.set()
            rendthrd.join()


async def studio_video_quality(app):
    # Studio has a dedicated loopback-only process. aiortc reads this setting
    # when creating an encoder. Leave bandwidth feedback and limits untouched.
    from aiortc.codecs import h264

    previous = h264.DEFAULT_BITRATE
    h264.DEFAULT_BITRATE = min(3_000_000, h264.MAX_BITRATE)
    try:
        yield
    finally:
        h264.DEFAULT_BITRATE = previous


def create_app(opt, rtc_manager):
    appasync = web.Application(client_max_size=1024**2*100)
    appasync["llm_response"] = llm_response
    appasync["comment_queue_manager"] = CommentQueueManager()
    token = os.getenv('COMMENT_API_TOKEN', '').strip()
    if os.getenv('KOL_STUDIO') == '1':
        from server.studio_collector import StudioCollector

        token = token or secrets.token_urlsafe(32)
        appasync['studio_origin'] = f'http://127.0.0.1:{opt.listenport}'
        appasync['studio_collector'] = StudioCollector(opt.listenport, token, session_manager.has_session)
        if opt.transport == 'webrtc':
            appasync.cleanup_ctx.append(studio_video_quality)
    appasync['comment_api_token'] = token
    appasync["opt"] = opt
    appasync["rtc_manager"] = rtc_manager

    appasync.on_shutdown.append(on_shutdown)
    appasync.router.add_post("/offer", offer)
    appasync.router.add_get("/record/{sessionid}", download_record)

    # 注册 server/routes.py 中的通用 API 路由
    setup_routes(appasync)

    # Only the standard launcher serves cross-origin clients.
    if not appasync.get('studio_origin'):
        cors = aiohttp_cors.setup(appasync, defaults={
            "*": aiohttp_cors.ResourceOptions(
                allow_credentials=True,
                expose_headers="*",
                allow_headers="*",
            )
        })
        for route in list(appasync.router.routes()):
            cors.add(route)

        # /whep 注册在 CORS 之后：自行管理 OPTIONS，避免与 aiohttp_cors 冲突
        whep_resource = appasync.router.add_resource('/whep')
        whep_resource.add_route('POST', whep)
        whep_resource.add_route('OPTIONS', lambda _: web.Response(status=200))
    return appasync


def run_server(app):
    try:
        asyncio.run(serve(app))
    except KeyboardInterrupt:
        pass


async def serve(app):
    opt = app['opt']
    studio_origin = app.get('studio_origin')
    host = '127.0.0.1' if studio_origin else '0.0.0.0'
    loop = asyncio.get_running_loop()
    stopping = asyncio.Event()
    if os.name != 'nt':
        for signum in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(signum, stopping.set)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        site = web.TCPSite(runner, host, opt.listenport)
        await site.start()
        logger.info('HTTP server listening on http://%s:%s', host, opt.listenport)
        if studio_origin and os.getenv('KOL_STUDIO_NO_BROWSER') != '1':
            loop.run_in_executor(None, webbrowser.open, studio_origin + '/studio.html')
        if opt.transport == 'rtcpush':
            for k in range(opt.max_session):
                push_url = opt.push_url + (str(k) if k else '')
                await app['rtc_manager'].handle_rtcpush(push_url, str(k))
        await stopping.wait()
    finally:
        await runner.cleanup()


# os.environ['MKL_SERVICE_FORCE_INTEL'] = '1'
# os.environ['MULTIPROCESSING_METHOD'] = 'forkserver'                                                    
if __name__ == '__main__':
    mp.set_start_method('spawn')
    load_dotenv()  # Load environment variables from .env file, if it exists
    main()
    
    
    
