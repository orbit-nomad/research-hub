"""Refresh upcoming CCF A paper submission deadlines from the CCFDDL dataset."""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


SOURCE = "https://ccfddl.com/conference/allconf.json"
UTC = timezone.utc

# Strictly retain CCF-A venues directly relevant to Embodied AI, World Models,
# Video Generation, 3D Vision/Graphics, and Deep Learning research.
RELEVANT_CONFERENCES = frozenset({
    "CVPR",
    "ICCV",
    "NeurIPS",
    "ICML",
    "ICLR",
    "AAAI",
    "IJCAI",
    "ACL",
    "ACM SIGGRAPH",
    "SIGGRAPH",
    "SIGGRAPH Asia",
    "ACM MM",
})


def is_relevant_conference(name):
    return isinstance(name, str) and name.strip() in RELEVANT_CONFERENCES


def iso_utc(value):
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def submission_time(value, region):
    if not isinstance(value, str) or not isinstance(region, str):
        return None
    try:
        local = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        offset = re.fullmatch(r"UTC([+-])([0-9]{1,2})(?::([0-9]{2}))?", region)
        if offset:
            sign, hours, minutes = offset.groups()
            if int(minutes or 0) >= 60:
                return None
            delta = timedelta(hours=int(hours), minutes=int(minutes or 0))
            zone = timezone(delta if sign == "+" else -delta)
        elif region == "AoE":
            zone = timezone(timedelta(hours=-12))
        else:
            zone = ZoneInfo("America/Los_Angeles" if region == "PT" else region)
        return local.replace(tzinfo=zone).astimezone(UTC)
    except (ValueError, ZoneInfoNotFoundError):
        return None


def upcoming(series_list, now):
    items = []
    if not isinstance(series_list, list):
        raise ValueError("CCFDDL data is missing conference series")
    ranked = [s for s in series_list if isinstance(s, dict) and isinstance(s.get("rank"), dict)
              and s["rank"].get("ccf") == "A"]
    if not ranked:
        raise ValueError("CCFDDL data is missing ranked conference series")
    for series in ranked:
        if not is_relevant_conference(series.get("title")):
            continue
        for edition in series["confs"]:
            region = edition.get("timezone")
            for idx, round_info in enumerate(edition["timeline"]):
                expiry = submission_time(round_info.get("deadline"), region)
                if expiry is None or expiry <= now:
                    continue
                abstract = submission_time(round_info.get("abstract_deadline"), region)
                name = series["title"]
                items.append({
                    "id": f"{edition['id']}-{idx}",
                    "conference": name,
                    "title": f"{name} {edition['year']}",
                    "description": series.get("description", ""),
                    "year": edition["year"],
                    "rank": "A",
                    "category": series["sub"],
                    "round": round_info.get("comment", ""),
                    "deadline": iso_utc(expiry),
                    "deadline_local": round_info["deadline"],
                    "abstract_deadline": iso_utc(abstract) if abstract else None,
                    "timezone": region,
                    "url": edition["link"],
                })
    return sorted(items, key=lambda item: (item["deadline"], item["title"], item["id"]))


def synchronize(data_dir: Path):
    """Write one atomic snapshot and retain the last successful data on failure."""
    target = Path(data_dir) / "deadlines.json"
    now = datetime.now(UTC)
    try:
        req = Request(SOURCE, headers={"User-Agent": "research-hub/1.0"})
        with urlopen(req, timeout=30) as response:
            series = json.load(response)
        result = {"status": "ok", "items": upcoming(series, now), "updated_at": iso_utc(now)}
    except (OSError, HTTPException, ValueError, TypeError, AttributeError, KeyError) as exc:
        result = {"items": [], "updated_at": None}
        for candidate in (target, Path(__file__).parent / "seed" / "deadlines.json"):
            try:
                cached = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(cached.get("items"), list) and cached.get("updated_at"):
                    items = [item for item in cached["items"]
                             if isinstance(item, dict) and is_relevant_conference(item.get("conference"))
                             and isinstance(item.get("deadline"), str) and item["deadline"] > iso_utc(now)]
                    result = {**cached, "items": items}
                    break
            except (OSError, ValueError, TypeError, AttributeError, KeyError):
                continue
        result.update(status="stale" if result["updated_at"] else "error", error=str(exc))
    result.update(source=SOURCE, checked_at=iso_utc(now))
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as tmp:
        json.dump(result, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, target)
    return result
