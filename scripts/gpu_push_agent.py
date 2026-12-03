#!/usr/bin/env python3
"""Research Hub - standalone NVIDIA GPU push agent.

Runs the same `nvidia-smi` queries as the server's local poller and POSTs a
compact report to:

    POST {server}/api/telemetry/nodes/{node}/report
    Authorization: Bearer <token>

100% standard library, Python 3.9+ compatible, no `server` imports.

Usage:
    python3 scripts/gpu_push_agent.py \
        --server https://rh.example.com --node gpu-box-1 \
        --token-env RH_TELEMETRY_TOKEN --interval 10

Exit codes: 0 ok, 2 configuration / nvidia-smi unavailable, 1 report failure.
"""

from __future__ import annotations

import argparse
import csv
import datetime as _dt
import io
import ipaddress
import json
import logging
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

LOG = logging.getLogger("rh.gpu_push")

USER_AGENT = "ResearchHub/1.0 (+https://github.com/orbit-nomad/research-hub) GpuPushAgent"
GPU_QUERY = (
    "index,uuid,name,utilization.gpu,memory.used,memory.total,"
    "temperature.gpu,power.draw,power.limit"
)
APP_QUERY = "gpu_uuid,pid,process_name,used_memory"
NA_VALUES = {"", "n/a", "na", "[n/a]", "[not supported]", "not supported",
             "[unknown error]", "unknown", "none", "[none]", "-"}


class ConfigError(Exception):
    pass


class SmiError(Exception):
    pass


class ReportError(Exception):
    pass


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_number(value: Any) -> Optional[float]:
    """nvidia-smi cell -> float or None, safely handling `[N/A]` etc."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text.lower() in NA_VALUES:
        return None
    # nounits is requested, but tolerate trailing units / brackets.
    text = text.replace("[", "").replace("]", "")
    match = re.search(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", text)
    if not match:
        return None
    try:
        out = float(match.group(0))
    except ValueError:
        return None
    if out != out or out in (float("inf"), float("-inf")):  # NaN / inf
        return None
    return out


def parse_int(value: Any) -> Optional[int]:
    num = parse_number(value)
    return int(num) if num is not None else None


def _clean_name(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = " ".join(str(value).replace("\r", " ").replace("\n", " ").split())
    if text.lower() in NA_VALUES:
        return None
    return text or None


def _row_values(row: List[str]) -> List[str]:
    return [cell.strip() for cell in row]


def parse_gpu_csv(stdout: str) -> List[Dict[str, Any]]:
    gpus: List[Dict[str, Any]] = []
    reader = csv.reader(io.StringIO(stdout.replace("\r\n", "\n").replace("\r", "\n")),
                        skipinitialspace=True)
    for row in reader:
        if not row or not any(cell.strip() for cell in row):
            continue
        cells = _row_values(row)
        if cells and cells[0].lower() == "index":
            continue  # tolerate a header even though we ask for noheader
        cells += [""] * (9 - len(cells))
        index = parse_int(cells[0])
        gpu = {
            "index": index if index is not None else len(gpus),
            "uuid": _clean_name(cells[1]),
            "name": _clean_name(cells[2]),
            "util_pct": parse_number(cells[3]),
            "mem_used_mb": parse_number(cells[4]),
            "mem_total_mb": parse_number(cells[5]),
            "temp_c": parse_number(cells[6]),
            "power_w": parse_number(cells[7]),
            "power_limit_w": parse_number(cells[8]),
            "processes": [],
        }
        gpus.append(gpu)
    return gpus


def parse_apps_csv(stdout: str) -> List[Dict[str, Any]]:
    apps: List[Dict[str, Any]] = []
    reader = csv.reader(io.StringIO(stdout.replace("\r\n", "\n").replace("\r", "\n")),
                        skipinitialspace=True)
    for row in reader:
        if not row or not any(cell.strip() for cell in row):
            continue
        cells = _row_values(row)
        if cells and cells[0].lower() == "gpu_uuid":
            continue
        cells += [""] * (4 - len(cells))
        uuid = _clean_name(cells[0])
        if not uuid:
            continue
        apps.append({
            "gpu_uuid": uuid,
            "pid": parse_int(cells[1]),
            "name": _clean_name(cells[2]) or "unknown",
            "mem_mb": parse_number(cells[3]),
        })
    return apps


def attach_processes(gpus: List[Dict[str, Any]], apps: List[Dict[str, Any]]) -> None:
    by_uuid: Dict[str, Dict[str, Any]] = {}
    for gpu in gpus:
        uuid = gpu.get("uuid")
        if uuid:
            by_uuid[uuid] = gpu
            by_uuid[uuid.lower()] = gpu
    unmatched = 0
    for app in apps:
        uuid = str(app.get("gpu_uuid") or "")
        gpu = by_uuid.get(uuid) or by_uuid.get(uuid.lower())
        if gpu is None:
            unmatched += 1
            continue
        gpu["processes"].append({
            "pid": app.get("pid"),
            "name": app.get("name") or "unknown",
            "mem_mb": app.get("mem_mb"),
        })
    if unmatched:
        LOG.debug("%d compute app(s) referenced a GPU UUID not present in the GPU query", unmatched)


def _smi_binary() -> str:
    override = os.environ.get("RH_NVIDIA_SMI")
    if override:
        return override
    found = shutil.which("nvidia-smi")
    if not found:
        raise ConfigError(
            "nvidia-smi was not found on PATH; install the NVIDIA driver or set RH_NVIDIA_SMI"
        )
    return found


def _run_smi(binary: str, query: str, timeout: float) -> str:
    argv = [binary, "--query-" + query, "--format=csv,noheader,nounits"]
    try:
        proc = subprocess.run(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=max(1.0, timeout),
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired as exc:
        raise SmiError("nvidia-smi timed out after %.1fs" % timeout) from exc
    except OSError as exc:
        raise SmiError("could not execute nvidia-smi: %s" % exc) from exc
    if proc.returncode != 0:
        detail = " ".join((proc.stderr or "").split())[:240]
        raise SmiError("nvidia-smi exited %d%s" % (proc.returncode, (": " + detail) if detail else ""))
    return proc.stdout or ""


def collect(timeout: float = 5.0) -> List[Dict[str, Any]]:
    binary = _smi_binary()
    gpu_stdout = _run_smi(binary, "gpu=" + GPU_QUERY, timeout)
    gpus = parse_gpu_csv(gpu_stdout)
    if not gpus:
        raise SmiError("nvidia-smi returned no GPU rows")
    try:
        app_stdout = _run_smi(binary, "compute-apps=" + APP_QUERY, timeout)
        apps = parse_apps_csv(app_stdout)
    except SmiError as exc:
        # Process enumeration is optional (older drivers / MIG / permission).
        LOG.warning("compute-apps query failed (%s); continuing without process data", exc)
        apps = []
    attach_processes(gpus, apps)
    return gpus


def build_payload(gpus: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "gpus": gpus,
        "hostname": socket.gethostname(),
        "ts": utc_now_iso(),
    }


def report_url(server: str, node: str) -> str:
    base = server.rstrip("/")
    return base + "/api/telemetry/nodes/" + urllib.parse.quote(node, safe="") + "/report"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the telemetry bearer token to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            newurl, code, "refusing telemetry redirect", headers, fp
        )


def post_report(server: str, node: str, token: str, payload: Dict[str, Any],
                timeout: float) -> int:
    url = report_url(server, node)
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", None) or resp.getcode())
            resp.read(4096)
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = " ".join(exc.read(1024).decode("utf-8", "replace").split())[:200]
        except Exception:
            pass
        if exc.code in (401, 403):
            raise ReportError(
                "server rejected the telemetry token (HTTP %s); check --token / %s"
                % (exc.code, "RH_TELEMETRY_TOKEN")
            ) from exc
        raise ReportError(
            "report failed: HTTP %s%s" % (exc.code, (": " + detail) if detail else "")
        ) from exc
    except urllib.error.URLError as exc:
        raise ReportError("report failed: %s" % (exc.reason,)) from exc
    except (TimeoutError, OSError) as exc:
        raise ReportError("report failed: %s" % (exc,)) from exc
    if status < 200 or status >= 300:
        raise ReportError("report failed: HTTP %s" % status)
    return status


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gpu_push_agent.py",
        description="Research Hub - push NVIDIA GPU telemetry to a Research Hub node.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--server", required=True,
                        help="Research Hub base URL, e.g. http://127.0.0.1:8765")
    parser.add_argument("--node", required=True, help="node id/slug (as registered in Research Hub)")
    parser.add_argument("--token", default=None,
                        help="bearer token (prefer --token-env over the process list)")
    parser.add_argument("--token-env", default="RH_TELEMETRY_TOKEN",
                        help="environment variable to read the bearer token from")
    parser.add_argument("--interval", type=float, default=10.0, help="push interval in seconds")
    parser.add_argument("--once", action="store_true", help="push a single sample and exit")
    parser.add_argument("--timeout", type=float, default=8.0, help="HTTP timeout in seconds")
    parser.add_argument("--smi-timeout", type=float, default=5.0,
                        help="nvidia-smi timeout in seconds")
    parser.add_argument("--verbose", "-v", action="store_true", help="debug logging")
    return parser


def resolve(args: argparse.Namespace) -> Dict[str, Any]:
    server = (args.server or "").strip()
    parsed = urllib.parse.urlsplit(server)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConfigError("--server must be an absolute http(s) URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ConfigError("--server must not contain credentials, a query or a fragment")
    if parsed.scheme == "http":
        host = (parsed.hostname or "").lower()
        try:
            address = ipaddress.ip_address(host)
            private = address.is_loopback or address.is_private
        except ValueError:
            private = host == "localhost"
        if not private:
            raise ConfigError("plain HTTP is allowed only for loopback/private LAN servers")
    node = (args.node or "").strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", node):
        raise ConfigError("--node must be a lowercase slug (a-z0-9_-)")
    if args.interval is None or args.interval < 1:
        raise ConfigError("--interval must be >= 1 second")
    if args.timeout is None or args.timeout <= 0:
        raise ConfigError("--timeout must be > 0")
    if args.smi_timeout is None or args.smi_timeout <= 0:
        raise ConfigError("--smi-timeout must be > 0")

    token = args.token
    if token is None and args.token_env:
        token = os.environ.get(args.token_env, "")
    token = (token or "").strip()
    if not token:
        LOG.warning(
            "no telemetry token supplied; the server will only accept the report "
            "if it runs without tokens on loopback"
        )
    return {
        "server": server,
        "node": node,
        "token": token,
        "interval": float(args.interval),
        "once": bool(args.once),
        "timeout": float(args.timeout),
        "smi_timeout": float(args.smi_timeout),
        "watch": not bool(args.once),
    }


def configure_logging(verbose: bool) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S"))
    root = logging.getLogger("rh")
    root.handlers[:] = [handler]
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    root.propagate = False


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging(args.verbose)
    try:
        cfg = resolve(args)
    except ConfigError as exc:
        LOG.error("configuration error: %s", exc)
        return 2

    stop = threading.Event()

    def _stop(_signum, _frame):
        stop.set()

    try:
        signal.signal(signal.SIGINT, _stop)
        signal.signal(signal.SIGTERM, _stop)
    except (ValueError, OSError):  # pragma: no cover
        pass

    LOG.info("GPU push agent: node=%s -> %s every %.0fs%s",
             cfg["node"], report_url(cfg["server"], cfg["node"]),
             cfg["interval"], "" if cfg["watch"] else " (once)")

    while True:
        try:
            gpus = collect(cfg["smi_timeout"])
        except ConfigError as exc:
            LOG.error("%s", exc)
            return 2
        except SmiError as exc:
            LOG.error("could not collect GPU metrics: %s", exc)
            if not cfg["watch"]:
                return 2
            stop.wait(cfg["interval"])
            if stop.is_set():
                break
            continue

        payload = build_payload(gpus)
        try:
            status = post_report(cfg["server"], cfg["node"], cfg["token"], payload, cfg["timeout"])
            LOG.info("reported %d GPU%s (%d processes) -> HTTP %d",
                     len(gpus), "" if len(gpus) == 1 else "s",
                     sum(len(g.get("processes") or []) for g in gpus), status)
        except ReportError as exc:
            LOG.error("%s", exc)
            if not cfg["watch"]:
                return 1

        if not cfg["watch"]:
            return 0
        stop.wait(cfg["interval"])
        if stop.is_set():
            break

    LOG.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
