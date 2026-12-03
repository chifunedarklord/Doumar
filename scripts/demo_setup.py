"""Create private local-demo config once; never overwrite existing files."""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]


def initialize(root=ROOT):
    from cryptography.fernet import Fernet
    root = Path(root)
    (root/'server').mkdir(parents=True, exist_ok=True)
    desktop = 'DB_TYPE=sqlite\nTASKFLOW_API_URL=http://127.0.0.1:8787\nTASKFLOW_ALLOW_LOCAL_API=1\n'
    server = ('TASKFLOW_SERVER_DB=server-data/taskflow.sqlite\nPORT=8787\n'
        'GEMINI_API_KEY=\nTASKFLOW_AI_MODEL=gemini-3.1-flash-lite\n'
        'GOOGLE_CLIENT_ID=\nGOOGLE_CLIENT_SECRET=\n'
        'GOOGLE_REDIRECT_URI=http://127.0.0.1:8787/v1/google/callback\n'
        'GOOGLE_LOGIN_REDIRECT_URI=http://127.0.0.1:8787/v1/auth/social/google/callback\n'
        'TASKFLOW_TOKEN_ENCRYPTION_KEY=' + Fernet.generate_key().decode() + '\n'
        '# HTTPS public tunnel for VNPAY callbacks; see docs/DEMO.md\nTASKFLOW_PUBLIC_URL=\n'
        'VNPAY_TMN_CODE=\nVNPAY_HASH_SECRET=\n')
    created = []
    for path, content in ((root/'.env', desktop), (root/'server/.env', server)):
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            stream.write(content)
        created.append(str(path.relative_to(root)))
    return created


if __name__ == '__main__':
    created = initialize()
    print('Đã tạo: ' + ', '.join(created) if created else 'Giữ nguyên cấu hình đã có.')
    print('Nhập khóa trên máy vào server/.env; xem docs/DEMO.md. Không gửi khóa vào chat.')
