"""Schedule independent ingestion jobs while the hub is running."""
from datetime import datetime, time, timedelta
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
from time import sleep
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SHANGHAI = ZoneInfo('Asia/Shanghai')


def daily_delay():
    now = datetime.now(SHANGHAI)
    target = datetime.combine(now.date(), time(8), tzinfo=SHANGHAI)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def repeat(command, delay):
    environment = os.environ.copy()
    for key in ('RESEARCH_HUB_PASSWORD', 'RESEARCH_HUB_AGENT_TOKEN'):
        environment.pop(key, None)
    while True:
        try:
            subprocess.run([sys.executable, *command], cwd=ROOT, env=environment, check=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f'更新任务未成功 {command[0]} ({exc})', file=sys.stderr, flush=True)
        sleep(delay())


def quota_updates():
    from scripts.ai_quota import poll_cli_accounts

    while True:
        try:
            poll_cli_accounts()
        except Exception as exc:
            # A quota service failure should not stop the next scheduled check.
            print(f'额度检查暂不可用 ({type(exc).__name__})', file=sys.stderr, flush=True)
        sleep(30)


def start_updates():
    Thread(target=quota_updates, daemon=True, name='ai-quota').start()
    directory = os.environ['RESEARCH_HUB_DATA_DIR']
    tasks = [
        (['-m', 'scripts.feeds.sync', '--data-dir', directory], lambda: 1800),
        (['-m', 'scripts.papers.refresh', '--data-dir', directory], daily_delay),
    ]
    for command, delay in tasks:
        Thread(target=repeat, args=(command, delay), daemon=True).start()
