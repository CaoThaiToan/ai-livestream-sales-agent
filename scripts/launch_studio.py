#!/usr/bin/env python3
"""Chạy KOL AI Studio với Wav2Lip, đồ thị tuần 9, Gemini và giọng Lê Yến."""
import argparse
from getpass import getpass
import http.client
import json
import os
from pathlib import Path
import secrets
import shlex
import socket
import sys
import tempfile
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / '.week9-private'
COLLECTOR = ROOT / '.venv-collector/bin/python'
AST = ROOT / 'data/avatars/wav2lip256_avatar1'
PORT = 8010
HOST = '127.0.0.1'
BASE = f'http://{HOST}:{PORT}'
MODEL = 'gemini-3.5-flash-lite'
VERSION = '4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e'


def secret(prompt):
    if not sys.stdin.isatty():
        raise SystemExit('Hãy mở Terminal trên máy để nhập khóa.')
    while True:
        value = getpass(prompt + ' > ').strip()
        if value and len(value) <= 4096 and all(33 <= ord(c) <= 126 for c in value):
            return value
        print('Nhập lại bằng ký tự không dấu, không có khoảng trắng.')


def graph_context(run):
    from agent.knowledge_graph import build_graph, load_graph
    source = ROOT / 'data/week9'
    identity = json.loads((ROOT / 'reports/week9/integration-20261212/graph_identity.json').read_text())
    pins = identity['source_hashes']
    built = build_graph(source, run / 'graph', source_root=source, profile='current_catalog')
    if built.graph_version != VERSION or identity['graph_version'] != VERSION:
        raise SystemExit('Phiên bản graph khác bản tuần 9 đã chọn. Kiểm tra data/week9.')
    artifact = run / 'graph' / VERSION
    graph = load_graph(artifact, source_root=source, expected_graph_version=VERSION, expected_source_hashes=pins)
    print(f'GRAPH_OK  {len(graph.entities)} nút / {len(graph.facts)} dữ kiện / {len(graph.aliases)} bí danh')
    for folder in ('traces', 'receipts'):
        (run / folder).mkdir(mode=0o700)
    settings = dict(PY=sys.executable, ACCEPT_RUN=str(run), AGENT_RETRIEVAL_MODE='graph',
                    AGENT_GRAPH_SOURCE_ROOT=str(source), AGENT_GRAPH_ARTIFACT_DIR=str(artifact),
                    AGENT_GRAPH_VERSION=VERSION, AGENT_GRAPH_SOURCE_HASHES=json.dumps(pins, separators=(',', ':')),
                    AGENT_TRACE_DIR=str(run / 'traces'), AGENT_ACCEPTANCE_RECEIPT_DIR=str(run / 'receipts'))
    (run / 'context.sh').write_text(''.join('export ' + k + '=' + shlex.quote(v) + '\n' for k, v in settings.items()))
    return settings


def studio_configuration():
    from dotenv import dotenv_values

    config = dotenv_values(ROOT / '.env')

    def configured(name):
        return (os.environ.get(name) or '').strip() or (config.get(name) or '').strip()

    return dict(LLM_MODEL=configured('LLM_MODEL') or MODEL,
                GEMINI_API_KEY=configured('GEMINI_API_KEY'),
                VIETTEL_TTS_TOKEN=configured('VIETTEL_TTS_TOKEN'))


def studio_settings():
    settings = studio_configuration()
    settings['GEMINI_API_KEY'] = settings['GEMINI_API_KEY'] or secret('Gemini API key')
    settings['VIETTEL_TTS_TOKEN'] = settings['VIETTEL_TTS_TOKEN'] or secret('Viettel TTS token')
    return dict(settings, KOL_STUDIO='1', LLM_PROVIDER='gemini', COMMENT_API_TOKEN=secrets.token_urlsafe(32))


def avatar(studio):
    with socket.socket() as port:
        if port.connect_ex((HOST, PORT)) == 0:
            raise SystemExit('Cổng 8010 đang được dùng. Nếu là server cũ, nhấn Ctrl+C tại terminal đó rồi chạy lại.')
    for path in (ROOT / 'models/wav2lip.pth', AST / 'coords.pkl', AST / 'full_imgs', AST / 'face_imgs', COLLECTOR):
        if not path.exists():
            raise SystemExit('Thiếu tệp hoặc thư mục ' + str(path))
    run = Path(tempfile.mkdtemp(prefix='studio-' if studio else 'demo-', dir=PRIVATE))
    settings = graph_context(run)
    print('Thư mục phiên', run)
    if studio:
        settings.update(studio_settings())
        print('Khi máy chủ sẵn sàng, trình duyệt sẽ mở', BASE + '/studio.html', flush=True)
    else:
        model = input(f'Model Gemini [Enter để dùng {MODEL}] > ').strip() or MODEL
        settings.update(KOL_STUDIO='0', LLM_PROVIDER='gemini', LLM_MODEL=model,
                        GEMINI_API_KEY=secret('Gemini API key'),
                        VIETTEL_TTS_TOKEN=secret('Viettel TTS token'),
                        COMMENT_API_TOKEN=secret('Mật khẩu API bình luận tự chọn'))
        print('Khi server sẵn sàng, mở', BASE + '/webrtcapi.html', 'rồi nhấn Start.')
        print('Kết nối SID ở', BASE + '/comments.html', flush=True)
    os.execve(sys.executable, [sys.executable, 'app.py', '--transport', 'webrtc', '--model', 'wav2lip',
              '--avatar_id', 'wav2lip256_avatar1', '--tts', 'vietteltts', '--REF_FILE', 'hn-leyen',
              '--llm_provider', 'gemini', '--llm_model', settings['LLM_MODEL'], '--listenport', str(PORT),
              *(['--stun', ''] if studio else [])], {**os.environ, **settings})


def tiktok(minutes):
    from collectors.tiktok import parse_target
    try:
        target = parse_target(input('Tài khoản đang LIVE (@ten) > ').strip())
    except ValueError:
        raise SystemExit('Nhập @tên tài khoản chính xác, bỏ đường dẫn chia sẻ dài.')
    try:
        sid = str(UUID(input('SID sau khi nhấn Start > ').strip().strip("'\"")))
    except ValueError:
        raise SystemExit('SID chưa đúng. Lấy lại mã trong tab WebRTC đang phát avatar.')
    token = secret('Mật khẩu API bình luận đã đặt ở terminal A')
    connection = http.client.HTTPConnection(HOST, PORT, timeout=5)
    try:
        connection.request('GET', '/api/comment-queue?sessionid=' + sid, headers={'Authorization': 'Bearer ' + token})
        response = connection.getresponse()
        if response.status in (401, 403):
            raise SystemExit('Sai mật khẩu API bình luận. Chạy lại lệnh TikTok với đúng mật khẩu ở terminal A.')
        if response.status == 404:
            raise SystemExit('SID không hoạt động. Giữ tab WebRTC mở và lấy lại SID mới.')
        if response.status != 200:
            raise SystemExit(f'Máy chủ trả HTTP {response.status}. Kiểm tra terminal A.')
        snapshot = json.load(response)['data']
        if snapshot['intake_paused']:
            raise SystemExit('Bấm Tiếp tục nhận ở trang điều phối rồi chạy lại lệnh TikTok.')
    except (OSError, http.client.HTTPException):
        raise SystemExit('Chưa kết nối được với server ở cổng 8010. Kiểm tra terminal A.')
    finally:
        connection.close()
    out = PRIVATE / ('dispatch-demo-' + uuid4().hex)
    print(f'SID và mật khẩu hợp lệ. Thời gian tối đa {minutes} phút.')
    print('Thư mục bộ thu', out, flush=True)
    os.execve(COLLECTOR, [str(COLLECTOR), 'scripts/run_tiktok_collector.py', '--target', '@' + target,
              '--base-url', BASE, '--session-id', sid, '--output-dir', str(out),
              '--token-env', 'WEEK9_COMMENT_TOKEN', '--duration', str(minutes*60),
              '--max-age', '30', '--future-tolerance', '5'], {'WEEK9_COMMENT_TOKEN': token, 'PYTHONUTF8': '1'})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command')
    sub.add_parser('studio', help='Mở avatar và điều phối TikTok trong cùng một trang (mặc định)')
    sub.add_parser('avatar', help='Khởi động avatar và điều phối trên hai trang riêng')
    collect = sub.add_parser('tiktok', help='Kết nối thủ công với phiên avatar đang chạy')
    collect.add_argument('minutes', type=int, nargs='?', default=10, help='Số phút từ 1 đến 60, mặc định 10')
    args = parser.parse_args(argv)
    os.chdir(ROOT)
    os.umask(0o077)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    if args.command != 'tiktok':
        avatar(studio=args.command != 'avatar')
    elif 1 <= args.minutes <= 60:
        tiktok(args.minutes)
    else:
        parser.error('Số phút phải từ 1 đến 60.')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        raise SystemExit('\nĐã hủy thao tác.')
