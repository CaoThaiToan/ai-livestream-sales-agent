"""Start and stop the local Studio server together with its Ubuntu app window."""
import fcntl
import os
import socket
import subprocess
import sys
import time

from scripts.launch_studio import BASE, HOST, PORT, PRIVATE, ROOT, studio_configuration

TITLE = '--title=KOL Studio'
FIELDS = {'GEMINI_API_KEY': 'Gemini API key', 'VIETTEL_TTS_TOKEN': 'Viettel TTS token'}


def credentials():
    config = studio_configuration()
    missing = [key for key in FIELDS if not config[key]]
    if not missing:
        return {}
    while True:
        form = subprocess.run([
            'zenity', '--forms', TITLE, '--width=460', '--ok-label=Mở Studio',
            '--text=Nhập khóa dịch vụ để mở phòng. Khóa chỉ dùng cho lần mở này.',
            '--separator=\t', *('--add-password=' + FIELDS[key] for key in missing),
        ], capture_output=True, text=True)
        if form.returncode:
            return None
        values = [v.strip() for v in form.stdout.rstrip('\n').split('\t')]
        if len(values) == len(missing) and all(
            0 < len(v) <= 4096 and all(33 <= ord(c) <= 126 for c in v) for v in values
        ):
            return dict(zip(missing, values))
        subprocess.run(['zenity', '--warning', TITLE, '--text=Nhập đủ các khóa, không có khoảng trắng.'])


def listening():
    with socket.socket() as sock:
        sock.settimeout(0.25)
        return sock.connect_ex((HOST, PORT)) == 0


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def run_window(keys):
    # The launcher owns the server. Never hand the server's environment to Chrome.
    server = subprocess.Popen(
        [sys.executable, 'scripts/launch_studio.py', 'studio'], cwd=ROOT,
        env={**os.environ, **keys, 'KOL_STUDIO_NO_BROWSER': '1'},
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        progress = subprocess.Popen([
            'zenity', '--progress', '--pulsate', '--auto-close', TITLE, '--width=390',
            '--text=Đang tải avatar và chuẩn bị phòng…',
        ], stdin=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 120
            while not listening():
                if progress.poll() is not None:
                    return
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError('Không mở được máy chủ. Kiểm tra dữ liệu avatar, GPU và livetalking.log.')
                time.sleep(0.2)
        finally:
            stop(progress)
            progress.stdin.close()
        browser_env = {k: v for k, v in os.environ.items() if k not in (*FIELDS, 'COMMENT_API_TOKEN', 'LLM_API_KEY')}
        with subprocess.Popen([
            'google-chrome', '--app=' + BASE + '/studio.html',
            '--user-data-dir=' + str(PRIVATE / 'studio-chrome'),
            '--no-first-run', '--no-default-browser-check', '--disable-background-mode', '--start-maximized',
        ], env=browser_env) as window:
            while window.poll() is None:
                if server.poll() is not None:
                    stop(window)
                    raise RuntimeError('Máy chủ đã dừng. Hãy đóng và mở lại KOL Studio.')
                time.sleep(0.5)
            if window.returncode:
                raise RuntimeError('Không mở được cửa sổ Studio. Hãy kiểm tra Google Chrome.')
    finally:
        stop(server)


def main():
    os.umask(0o077)
    PRIVATE.mkdir(exist_ok=True, mode=0o700)
    with (PRIVATE / 'studio-desktop.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('KOL Studio đang mở. Dùng Alt+Tab để chuyển sang cửa sổ Studio.') from None
        if listening():
            raise RuntimeError('Cổng 8010 đang được sử dụng. Hãy đóng máy chủ cũ trước khi mở Studio.')
        keys = credentials()
        if keys is not None:
            run_window(keys)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError) as error:
        message = str(error) if isinstance(error, RuntimeError) else 'Kiểm tra Google Chrome, Zenity và thư mục dự án.'
        subprocess.run(['zenity', '--error', TITLE, '--text=' + message])
        raise SystemExit(1)
