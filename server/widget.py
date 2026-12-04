from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from threading import Lock
import time
from urllib.parse import urlsplit

from . import agents_hud, feeds, ideas, papers, storage, telemetry
from .config import http_url, redact

SIZES = ("large", "medium", "small", "lock")
TEMPLATE = Path(__file__).resolve().parent.parent / "clients" / "ios" / "research_hub_widget.js"
_CACHE = {}
_LOCK = Lock()
_MARKS = {"claude_code": "cc", "codex": "cx", "antigravity": "ag", "deepseek_harness": "ds",
          "gemini": "gm", "copilot": "cp"}
_STATE = {"ok": "ok", "warning": "warn", "critical": "crit", "exhausted": "exh",
          "unknown": "unk", "unavailable": "unk"}
_DIST = {"oral": "OR", "spotlight": "SP", "highlight": "HL", "award": "AW"}
_VENUES = {"NeurIPS": "NeurIPS", "ACM MM": "ACMMM"}


def initialize(cfg):
    with _LOCK:
        _CACHE.clear()


def _fit(text, length):
    text = redact(str(text or ""))
    return text if len(text) <= length else text[:length - 1] + "…"


def _seconds(value):
    if not value:
        return 0
    from datetime import datetime
    try:
        cleaned = value[:-1] + "+00:00" if value.endswith("Z") else value
        return max(0, int(datetime.fromisoformat(cleaned).timestamp() - time.time()))
    except (AttributeError, ValueError, OverflowError, OSError):
        return 0


def _agent_rows(snapshot):
    rows = []
    for agent in snapshot["items"]:
        mark = _MARKS.get(agent["agent_id"])
        if not mark:
            continue
        used = agent["primary_used_pct"]
        row = {"k": mark, "p": int(round(used)) if used is not None else -1,
               "s": _STATE.get(agent["status"], "unk"), "r": _seconds(agent["resets_at"]),
               "x": int(agent["exhausted"])}
        if balance := agent.get("balance"):
            units = {"CNY": "¥", "USD": "$", "EUR": "€"}
            unit = units.get(balance.get("currency"), str(balance.get("currency", "")) + " ")
            if balance["amount"] is not None:
                row["b"] = _fit(f"{unit}{balance['amount']:g}", 10)
        rows.append(row)
    return rows


def _run_rows(runs):
    db = storage.hub_db()
    output = []
    for run in runs[:2]:
        loss = run["summary"].get("train/loss", {})
        if not loss:
            loss = next(iter(run["summary"].values()), {})
        value = loss.get("value")
        if run["is_demo"]:
            curve = telemetry._demo()["metrics"].get(run["id"], {}).get("train/loss", [])
            prior = curve[-2][1] if len(curve) > 1 else None
        else:
            record = db.execute("SELECT value FROM metrics WHERE run_id=? AND key='train/loss' AND step<? ORDER BY step DESC LIMIT 1",
                                (run["id"], loss.get("step", 0))).fetchone()
            prior = record[0] if record else None
        trend = (value > prior) - (value < prior) if prior is not None and value is not None else 0
        output.append({"n": _fit(run["name"], 16), "s": "run", "st": loss.get("step", 0),
                       "l": round(value, 4) if value is not None else None, "tr": trend})
    return output


def _data(size):
    agents = agents_hud.snapshot()
    gpu, runs, gpu_state = telemetry.overview()
    deadlines = feeds.list_deadlines(limit=200)
    upcoming = [row for row in deadlines["items"] if row["seconds_left"] is not None and row["seconds_left"] > 0]
    upcoming = upcoming[:1 if size in ("small", "lock") else 3]
    result = {"v": 1, "t": storage.now_iso(), "ag": _agent_rows(agents),
              "ddl": [{"c": _fit(row["conf_title"], 16), "y": row["year"], "d": row["seconds_left"],
                       "u": {"ok": "ok", "warning": "warn", "critical": "crit", "past": "past"}[row["urgency"]]}
                      for row in upcoming]}
    modes = [agents["source_mode"], deadlines["source_mode"]]
    if size != "lock":
        result["gpu"] = {"n": gpu["nodes_online"], "g": gpu["gpus_total"], "b": gpu["gpus_busy"],
                         "u": int(round(gpu["avg_util_pct"])), "h": int(round(gpu["hottest_c"])), "d": int(gpu["is_demo"])}
        modes.append(gpu_state["source_mode"])
    if size in ("medium", "large"):
        radar = papers.list_papers(day="latest", limit=3)
        result["run"] = _run_rows(runs)
        result["pap"] = [{"i": row["id"], "t": _fit(row["title"], 56),
                          "v": _fit(_VENUES.get(row["venue"], row["venue"]), 12) + str(row["venue_year"])[-2:],
                          "x": _DIST[row["distinction"]]} for row in radar["items"]]
        modes.append(radar["source_mode"])
    if size == "large":
        news = feeds.list_news(limit=2)
        result["nw"] = [{"s": "jq" if row["source"] == "jiqizhixin" else "zh",
                         "t": _fit(row["title"], 40)} for row in news["items"]]
        result["idea"] = [{"i": row["id"], "t": _fit(row["title"], 40)} for row in ideas.list_ideas(limit=2)["items"]]
        modes.append(news["source_mode"])
    result["m"] = min(modes, key=("seed", "cached", "live").index)
    return result


def _encode(obj):
    return storage.dumps(obj).encode("utf-8")


def _compact(obj):
    if len(_encode(obj)) <= 2048:
        return obj
    for length in (40, 32, 24):
        for key in ("pap", "nw", "idea"):
            for row in obj.get(key, []):
                row["t"] = _fit(row["t"], length)
        if len(_encode(obj)) <= 2048:
            return obj
    for key in ("idea", "nw", "pap", "run"):
        if key in ("idea", "nw"):
            obj.pop(key, None)
        else:
            obj[key] = obj.get(key, [])[:2 if key == "pap" else 1]
        if len(_encode(obj)) <= 2048:
            return obj
    return {key: obj[key] for key in ("v", "t", "m", "ag")}


def _payload(size):
    if size not in SIZES:
        raise storage.invalid("size", "unknown widget size")
    with _LOCK:
        now = time.monotonic()
        entry = _CACHE.get(size)
        if not entry or entry[0] <= now:
            body = _encode(_compact(_data(size)))
            if len(body) > 2048:
                raise RuntimeError("Widget byte cap exceeded")
            entry = _CACHE[size] = (now + 30, body, '"w/' + hashlib.sha1(body).hexdigest()[:16] + '"')
        return entry[1:]


def build_payload(size="large"):
    return json.loads(_payload(size)[0])


def render_script(server_url, size="large"):
    if size not in SIZES:
        raise storage.invalid("size", "unknown widget size")
    if not isinstance(server_url, str) or len(server_url) > 1024 or not http_url(server_url):
        raise storage.invalid("server", "expected an HTTP(S) base URL")
    parts = urlsplit(server_url)
    if parts.query or parts.fragment:
        raise storage.invalid("server", "unexpected query or fragment")
    if not TEMPLATE.is_file():
        raise storage.not_found("Widget script template not found")
    base = json.dumps(server_url.rstrip("/"), ensure_ascii=True)
    script = TEMPLATE.read_text(encoding="utf-8")
    script = re.sub(r'(?m)^const BASE = "__RESEARCH_HUB_URL__";', lambda _: f"const BASE = {base};", script, count=1)
    script = re.sub(r'(?m)^const TOKEN = "__RESEARCH_HUB_TOKEN__";', 'const TOKEN = "";', script, count=1)
    family = "accessoryRectangular" if size == "lock" else size
    script = re.sub(r'(?m)(^  if \(family\.indexOf\("accessory"\) === 0\) return "accessoryRectangular";\n)  return "large";',
                    lambda match: match[1] + f"  return {json.dumps(family)};", script, count=1)
    return script


def register_routes(router):
    from .app import HTTPResponse

    @router.add("GET", "/api/widget")
    def widget(ctx):
        body, etag = _payload(ctx.text("size", "large"))
        headers = {"Content-Type": "application/json; charset=utf-8", "ETag": etag,
                   "Cache-Control": "private, no-cache", "Vary": "Authorization"}
        requested = ctx.handler.headers.get("If-None-Match", "")
        if any(tag.strip() in (etag, "W/" + etag, "*") for tag in requested.split(",")):
            return HTTPResponse(304, headers=headers)
        return HTTPResponse(200, body, headers)

    @router.add("GET", "/api/widget/script")
    def script(ctx):
        if ctx.text("embed_token") not in (None, "0", "1"):
            raise storage.invalid("embed_token", "expected 0 or 1")
        return HTTPResponse(200, render_script(ctx.text("server", max_length=1024) or ctx.public_url,
                                               ctx.text("size", "large")),
                            {"Content-Type": "text/javascript; charset=utf-8", "Cache-Control": "private, no-store",
                             "Content-Disposition": 'inline; filename="research_hub_widget.js"'})
