"""Own a fixed-domain ngrok tunnel for the local desktop API."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from core.local_server import NoRedirect, stop_owned

INSPECTOR = 'http://127.0.0.1:4040/api/tunnels'
LOOPBACK = ('127.0.0.1', 'localhost')
NGROK_SUFFIXES = ('.ngrok-free.dev', '.ngrok-free.app', '.ngrok.app', '.ngrok.dev', '.ngrok.io')


def read_json(url, limit=65536):
    request = Request(url, headers={'ngrok-skip-browser-warning': '1'})
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=1) as response:
        return json.loads(response.read(limit))


def read_tunnels():
    try:
        data = read_json(INSPECTOR)
        tunnels = data.get('tunnels') if isinstance(data, dict) else None
        return tunnels if isinstance(tunnels, list) else None
    except (OSError, ValueError):
        return None


def matching_tunnel(tunnel, public, api):
    if not isinstance(tunnel, dict) or tunnel.get('public_url', '').rstrip('/') != public:
        return False
    config = tunnel.get('config') or {}
    addr = str(config.get('addr', ''))
    if addr.isdigit():
        addr = 'http://127.0.0.1:' + addr
    elif '://' not in addr:
        addr = 'http://' + addr
    try:
        target, expected = urlsplit(addr), urlsplit(api)
        return (target.scheme == expected.scheme and target.hostname in LOOPBACK
                and target.port == expected.port and target.path in ('', '/')
                and not target.username and not target.password and not target.query and not target.fragment)
    except ValueError:
        return False


def tunnel_ready(public, api):
    tunnels = read_tunnels()
    if not tunnels or not any(matching_tunnel(item, public, api) for item in tunnels):
        return False
    try:
        data = read_json(public + '/health')
        return isinstance(data, dict) and data.get('status') == 'ok'
    except (OSError, ValueError):
        return False


@contextmanager
def local_tunnel(root=None, timeout=25):
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    from dotenv import dotenv_values
    config = {**dotenv_values(root / 'server' / '.env'), **os.environ}
    api = os.environ.get('TASKFLOW_API_URL', '').rstrip('/')
    public = (config.get('TASKFLOW_PUBLIC_URL') or '').strip().rstrip('/')
    local = urlsplit(api)
    endpoint = urlsplit(public)
    if (local.scheme != 'http' or local.hostname not in LOOPBACK
            or not endpoint.hostname or not endpoint.hostname.endswith(NGROK_SUFFIXES)):
        yield
        return
    if (endpoint.scheme != 'https' or endpoint.path or endpoint.query or endpoint.fragment
            or endpoint.username or endpoint.password or endpoint.port not in (None, 443)):
        raise RuntimeError('TASKFLOW_PUBLIC_URL cần là tên miền ngrok HTTPS, không có đường dẫn.')
    if tunnel_ready(public, api):
        yield
        return
    if read_tunnels() is not None:
        raise RuntimeError('Ngrok đang chạy nhưng tunnel chưa sẵn sàng hoặc không khớp tên miền/cổng API. Kiểm tra ngrok tại http://127.0.0.1:4040.')
    binary = shutil.which('ngrok')
    if not binary:
        raise RuntimeError('Chưa tìm thấy ngrok. Cài ngrok vào PATH và cấu hình authtoken trước khi chạy app.')
    log_path = root / 'server-data' / 'ngrok-startup.log'
    log_path.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    if config.get('NGROK_AUTHTOKEN'):
        env['NGROK_AUTHTOKEN'] = config['NGROK_AUTHTOKEN']
    options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
    with log_path.open('a', encoding='utf-8') as output:
        try:
            process = subprocess.Popen([binary, 'http', api, '--url='+public, '--inspect=false', '--log=stdout'],
                                       cwd=root, env=env, stdout=output, stderr=subprocess.STDOUT, **options)
        except OSError as exc:
            raise RuntimeError(f'Không bật được ngrok. Xem nhật ký: {log_path}') from exc
        try:
            deadline = time.monotonic() + timeout
            while process.poll() is None and time.monotonic() < deadline:
                if tunnel_ready(public, api):
                    print('[TaskFlow] Ngrok đã sẵn sàng.')
                    yield
                    return
                time.sleep(0.2)
            raise RuntimeError(f'Ngrok chưa sẵn sàng. Kiểm tra mạng, authtoken và quyền sử dụng tên miền. Xem nhật ký: {log_path}')
        finally:
            stop_owned(process)
