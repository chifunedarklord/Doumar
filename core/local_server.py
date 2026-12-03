"""Start and own a development API only when the desktop uses loopback."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def api_ready(url):
    try:
        # Loopback probes must not pass through a configured HTTP proxy.
        with build_opener(ProxyHandler({}), NoRedirect()).open(url + '/health', timeout=0.5) as response:
            data = json.loads(response.read(4096))
            return response.status == 200 and isinstance(data, dict) and data.get('status') == 'ok'
    except (OSError, ValueError):
        return False


def stop_owned(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@contextmanager
def local_api(root=None, timeout=15):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    url = os.environ.get('TASKFLOW_API_URL', '').strip().rstrip('/')
    if not url:
        url = 'http://127.0.0.1:8787'
        os.environ['TASKFLOW_API_URL'] = url
    parts = urlsplit(url)
    if parts.scheme != 'http' or parts.hostname not in ('127.0.0.1', 'localhost'):
        yield
        return
    if parts.path or parts.query or parts.fragment or parts.username or parts.password:
        raise RuntimeError('Địa chỉ API cục bộ không hợp lệ; dùng http://127.0.0.1:8787.')
    os.environ['TASKFLOW_ALLOW_LOCAL_API'] = '1'
    if api_ready(url):
        yield
        return

    log_path = root / 'server-data' / 'api-startup.log'
    log_path.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    # Read server secrets into the child environment only.
    from dotenv import dotenv_values
    defaults = {key: value for key, value in dotenv_values(root / 'server' / '.env').items() if value is not None}
    env = {**defaults, **env}
    env['PORT'] = str(parts.port or 80)
    env['PYTHONUNBUFFERED'] = '1'
    options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
    with log_path.open('a', encoding='utf-8') as output:
        try:
            process = subprocess.Popen([sys.executable, '-m', 'server.app'], cwd=root,
                                       env=env, stdout=output, stderr=subprocess.STDOUT, **options)
        except OSError as exc:
            raise RuntimeError(f'Không khởi động được server. Xem nhật ký: {log_path}') from exc
        try:
            deadline = time.monotonic() + timeout
            while process.poll() is None and time.monotonic() < deadline:
                if api_ready(url):
                    print('[TaskFlow] Server API đã sẵn sàng.')
                    yield
                    return
                time.sleep(0.1)
            raise RuntimeError(f'Server chưa sẵn sàng hoặc cổng đang bị chiếm. Xem nhật ký: {log_path}')
        finally:
            stop_owned(process)
