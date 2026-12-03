"""Secret-free preflight. Live calls are opt-in, never run by unit QA."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]


def inspect_config(config):
    def has(*keys):
        return all(isinstance(config.get(k), str) and bool(config[k].strip()) for k in keys)
    from cryptography.fernet import Fernet
    try:
        Fernet((config.get('TASKFLOW_TOKEN_ENCRYPTION_KEY') or '').encode())
        encrypted = True
    except (ValueError, TypeError):
        encrypted = False
    from urllib.parse import urlsplit
    parts = urlsplit(config.get('TASKFLOW_PUBLIC_URL') or '')
    public = parts.scheme == 'https' and bool(parts.hostname) and not parts.username and not parts.password
    return {'gemini_key': has('GEMINI_API_KEY'), 'encryption_key': encrypted,
        'google_login': has('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_LOGIN_REDIRECT_URI'),
        'google_calendar': has('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_REDIRECT_URI') and encrypted,
        'vnpay_sandbox': has('VNPAY_TMN_CODE', 'VNPAY_HASH_SECRET') and public,
        'public_https_url': public}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live-gemini', action='store_true', help='Gọi Gemini thật, có thể dùng quota/tính phí của tài khoản.')
    parser.add_argument('--live-api', action='store_true', help='Chỉ kiểm tra /health tại localhost.')
    args = parser.parse_args()
    from dotenv import dotenv_values
    config = dict(dotenv_values(ROOT/'server/.env'))
    desktop = dict(dotenv_values(ROOT/'.env'))
    results = {'python': platform.python_version(), 'platform': platform.system(),
        'configuration_only': inspect_config(config),
        'desktop_uses_local_api': desktop.get('TASKFLOW_API_URL') == 'http://127.0.0.1:8787',
        'tesseract_installed': bool(shutil.which('tesseract'))}
    results['versions'] = {}
    for package in ('flet', 'SQLAlchemy', 'google-genai', 'cryptography'):
        try: results['versions'][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError: results['versions'][package] = 'MISSING'
    if args.live_gemini:
        if not config.get('GEMINI_API_KEY'):
            results['live_gemini'] = 'MISSING_KEY'
        else:
            try:
                from google import genai
                from google.genai import types
                client = genai.Client(api_key=config['GEMINI_API_KEY'], http_options=types.HttpOptions(timeout=45000))
                try:
                    reply = client.models.generate_content(model=config.get('TASKFLOW_AI_MODEL') or 'gemini-3.1-flash-lite',
                        contents='Trả lời đúng một từ: OK', config=types.GenerateContentConfig(max_output_tokens=128))
                    results['live_gemini'] = 'PASS' if reply.text and reply.text.strip() else 'EMPTY'
                finally:
                    client.close()
            except Exception as exc:
                # Never echo provider exceptions; some contain sensitive request details.
                results['live_gemini'] = 'ERROR:' + type(exc).__name__
    if args.live_api:
        from urllib.request import urlopen
        try:
            with urlopen('http://127.0.0.1:8787/health', timeout=5) as response:
                results['live_api'] = 'PASS' if json.load(response).get('status') == 'ok' else 'ERROR'
        except Exception as exc:
            results['live_api'] = 'ERROR:' + type(exc).__name__
    print(json.dumps(results, ensure_ascii=False, indent=2))
    required = list(results['configuration_only'].values()) + [results['desktop_uses_local_api']]
    failures = any(str(results.get(k, '')).startswith(('ERROR', 'MISSING', 'EMPTY')) for k in ('live_api', 'live_gemini'))
    return 0 if all(required) and not failures and 'MISSING' not in results['versions'].values() else 1


if __name__ == '__main__':
    sys.exit(main())
