"""Run an instrumented experiment, monitor a GPU machine, or resend offline events."""
import argparse
from contextlib import closing, ExitStack
import csv
import fcntl
from http.client import HTTPException
import io
import json
import os
from pathlib import Path
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import uuid


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post(url, payload):
    endpoint = os.environ["RESEARCH_HUB_URL"].rstrip("/") + "/api/experiments/" + url
    request = Request(endpoint, data=json.dumps(payload).encode(), headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.environ["RESEARCH_HUB_AGENT_TOKEN"],
    })
    with build_opener(NoRedirects()).open(request, timeout=4) as response:
        return json.load(response)


def inventory():
    fields = "index,name,utilization.gpu,memory.used,memory.total,temperature.gpu"
    try:
        proc = subprocess.run(["nvidia-smi", "--query-gpu=" + fields, "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=4, check=True)
        devices = []
        for row in csv.reader(io.StringIO(proc.stdout), skipinitialspace=True):
            if not row:
                continue
            idx, name, *readings = row
            if len(readings) != 4:
                raise ValueError("Unexpected GPU readings")
            gpu = {"index": int(idx), "name": name}
            for key, value in zip(("utilization", "memory_used_mb", "memory_total_mb", "temperature_c"), readings):
                gpu[key] = int(value) if value.strip().isdigit() else None
            devices.append(gpu)
        return {"gpus": devices, "note": "" if devices else "未检测到 NVIDIA GPU"}
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"gpus": [], "note": "无法读取 nvidia-smi；请检查 NVIDIA 驱动与工具"}


def spool_directory():
    directory = Path(os.environ.get("RESEARCH_HUB_SPOOL", "~/.local/state/research-hub/spool")).expanduser()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    return directory


class Spool:
    """Keep an exclusive process lock and a sequenced outbox on the GPU host."""
    def __init__(self, path, metadata=None):
        self.path = path
        self.mutex = threading.Lock()
        with ExitStack() as opened:
            self.lockfile = opened.enter_context(open(path.with_suffix(".lock"), "a+"))
            fcntl.flock(self.lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
            uri = path.resolve().as_uri() + ("?mode=rwc" if metadata is not None else "?mode=rw")
            self.db = sqlite3.connect(uri, uri=True, check_same_thread=False)
            opened.callback(self.db.close)
            destination = os.environ["RESEARCH_HUB_URL"].rstrip("/")
            if metadata is not None:
                self.db.executescript("""
                    CREATE TABLE meta (body TEXT, finished INTEGER DEFAULT 0);
                    CREATE TABLE events (seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, at REAL, value TEXT);
                """)
                stored = dict(metadata, destination=destination)
                with self.db:
                    self.db.execute("INSERT INTO meta(body) VALUES(?)", (json.dumps(stored),))
            row = self.db.execute("SELECT body FROM meta").fetchone()
            self.metadata = json.loads(row[0]) if row and isinstance(row[0], str) else None
            if not isinstance(self.metadata, dict):
                raise ValueError("Invalid experiment queue metadata")
            # Older queues did not record the destination and use the configured hub.
            if self.metadata.pop("destination", destination) != destination:
                raise ValueError("队列属于另一个工作台，请使用创建实验时的 RESEARCH_HUB_URL 续传")
            opened.pop_all()

    def add(self, kind, value):
        self.add_batch([(kind, value)])

    def add_batch(self, events):
        now = time.time()
        with self.mutex, self.db:
            self.db.executemany("INSERT INTO events(kind,at,value) VALUES(?,?,?)",
                                [(kind, now, json.dumps(value, ensure_ascii=False)) for kind, value in events])
            if events and events[-1][0] == "exit":
                self.db.execute("UPDATE meta SET finished=1")

    def drain_batch(self):
        with self.mutex:
            rows = self.db.execute("SELECT seq,kind,at,value FROM events ORDER BY seq LIMIT 48").fetchall()
        if not rows:
            return False
        events = [dict(seq=s, kind=k, at=a, value=json.loads(v)) for s, k, a, v in rows]
        response = post("events", {**self.metadata, "events": events})
        if not isinstance(response, dict) or type(response.get("ack")) is not int or response["ack"] < rows[-1][0]:
            raise ValueError("Invalid server acknowledgement")
        with self.mutex, self.db:
            self.db.execute("DELETE FROM events WHERE seq<=?", (rows[-1][0],))
        return True

    def close(self):
        with self.lockfile:
            with self.mutex, closing(self.db):
                empty = not self.db.execute("SELECT 1 FROM events LIMIT 1").fetchone()
                done = self.db.execute("SELECT finished FROM meta").fetchone()[0]
            if empty and done:
                self.path.unlink()
                self.path.with_suffix(".lock").unlink(missing_ok=True)
            return empty


NETWORK_ERRORS = (OSError, HTTPException, ValueError)


def uploader(spool, stop):
    reported = False
    while not stop.is_set():
        try:
            sent = spool.drain_batch()
            if reported:
                print("[research-hub] 已恢复连接", file=sys.stderr)
            reported = False
            if not sent:
                stop.wait(0.6)
        except NETWORK_ERRORS as err:
            if not reported:
                print(f"[research-hub] 暂存至本机，稍后重试 ({err})", file=sys.stderr)
                reported = True
            stop.wait(5)


def heartbeat(spool, stop):
    while not stop.is_set():
        sample = inventory()
        if not stop.is_set():
            spool.add("heartbeat", sample)
        stop.wait(12)


ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
PROGRESS = re.compile(r"(?:RESEARCH_HUB_PROGRESS\s*=\s*|(?=\d+(?:\.\d+)?%\s*\|))(\d+(?:\.\d+)?)")


def log_events(raw):
    line = ANSI.sub("", raw.decode(errors="replace"))
    events = [("log", line[i:i+4000]) for i in range(0, max(len(line), 1), 4000)]
    match = PROGRESS.search(line)
    if match and 0 <= float(match[1]) <= 100:
        events.append(("progress", float(match[1])))
    return events


def copy_output(pipe, spool):
    remainder = b""
    while chunk := os.read(pipe.fileno(), 16384):
        sys.stdout.buffer.write(chunk)
        sys.stdout.buffer.flush()
        lines = re.split(b"\r\n|[\n\r]", remainder + chunk)
        remainder = lines.pop()
        if len(remainder) > 16384:
            lines.append(remainder)
            remainder = b""
        events = [event for line in lines for event in log_events(line)]
        if events:
            spool.add_batch(events)
    if remainder:
        spool.add_batch(log_events(remainder))


def run(args, host):
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        raise SystemExit("run requires a command after --")
    rid = str(uuid.uuid4())
    name = args.name or Path(command[0]).name
    if not name.strip() or len(name) > 300:
        raise SystemExit("Experiment name must contain 1–300 characters")
    metadata = {"id": rid, "host": host, "name": name, "started": time.time()}
    spool = Spool(spool_directory() / (rid + ".db"), metadata)
    spool.add("start", None)
    print(f"[research-hub] {name} · {rid}", file=sys.stderr)
    stop = threading.Event()
    threads = [threading.Thread(target=fn, args=(spool, stop), daemon=True) for fn in (uploader, heartbeat)]
    for thread in threads:
        thread.start()
    exit_code = 1
    child = None
    try:
        env = os.environ.copy()
        env.pop("RESEARCH_HUB_AGENT_TOKEN", None)
        child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 start_new_session=True, env=env)
        def forward(signum, _frame):
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signum)
                except ProcessLookupError:
                    pass
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, forward)
        copy_output(child.stdout, spool)
        exit_code = child.wait()
    except OSError as err:
        spool.add("log", str(err))
        print(err, file=sys.stderr)
        exit_code = 127
    finally:
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            child.wait()
        stop.set()
        for thread in threads:
            thread.join()
        spool.add("exit", exit_code)
        try:
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline and spool.drain_batch():
                pass
        except NETWORK_ERRORS:
            pass
        if not spool.close():
            print("[research-hub] 尚有待发送记录；运行 python3 -m experiments.agent sync 续传", file=sys.stderr)
    return exit_code if exit_code >= 0 else 128-exit_code


def sync():
    errors = False
    for path in spool_directory().glob("*.db"):
        try:
            try:
                spool = Spool(path)
            except BlockingIOError:
                continue  # The active experiment still owns this queue.
            with closing(spool):
                while spool.drain_batch():
                    pass
        except (OSError, HTTPException, TypeError, ValueError, sqlite3.Error) as err:
            print(f"[research-hub] {path.name}: {err}", file=sys.stderr)
            errors = True
    return int(errors)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmds = p.add_subparsers(dest="action", required=True)
    launch = cmds.add_parser("run")
    launch.add_argument("--name")
    launch.add_argument("command", nargs=argparse.REMAINDER)
    cmds.add_parser("sync")
    cmds.add_parser("monitor")
    args = p.parse_args()
    url = urlsplit(os.environ.get("RESEARCH_HUB_URL", ""))
    if not url.hostname or url.username or url.password or url.query or url.fragment or not (
        url.scheme == "https" or url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        p.error("Set RESEARCH_HUB_URL to an HTTPS URL or http://127.0.0.1:<port>")
    if not os.environ.get("RESEARCH_HUB_AGENT_TOKEN"):
        p.error("Set RESEARCH_HUB_AGENT_TOKEN")
    host = os.environ.get("RESEARCH_HUB_HOST", socket.gethostname())
    if not host.strip() or len(host) > 200:
        p.error("Host name must contain 1–200 characters")
    if args.action == "run":
        return run(args, host)
    if args.action == "sync":
        return sync()
    try:
        while True:
            try:
                post("host", {"host": host, "at": time.time(), **inventory()})
            except NETWORK_ERRORS as err:
                print(f"[research-hub] {err}", file=sys.stderr)
            time.sleep(12)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
