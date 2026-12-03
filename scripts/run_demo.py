"""Same entry point on Windows and Linux; app also starts its local API."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('component', choices=('app', 'api', 'worker', 'check'))
    args = parser.parse_args()
    commands = {'app': ['main.py'], 'api': ['-m', 'server.app'],
                'worker': ['-m', 'server.calendar_worker'], 'check': ['scripts/demo_check.py']}
    try:
        return subprocess.call([sys.executable, *commands[args.component]], cwd=ROOT)
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    sys.exit(main())
