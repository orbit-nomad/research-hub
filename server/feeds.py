from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
import re
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

from . import net, storage
from .config import Config, DEFAULT_JIQIZHIXIN_RSS, http_url, redact, settings

NEWS_LABELS = {"jiqizhixin": "机器之心", "zaihua": "在花科技圈"}
CONFERENCES = {
    "cvpr": "AI/cvpr", "iccv": "AI/iccv", "neurips": "AI/nips", "icml": "AI/icml", "iclr": "AI/iclr",
    "aaai": "AI/aaai", "ijcai": "AI/ijcai", "acl": "AI/acl", "siggraph": "CG/sig", "acmmm": "CG/mm",
}


def _date(value):
    for parse in (storage.iso_utc, lambda text: storage.iso_utc(parsedate_to_datetime(text))):
        try:
            return parse(value)
        except (ValueError, TypeError, AttributeError, OverflowError):
            pass
    return None


def _news(source, guid, title, summary, url, author, image, published):
    if not title or not http_url(url):
        return None
    return {"id": source + ":" + hashlib.sha1((guid or url).encode()).hexdigest()[:16], "source": source,
            "title": title[:500], "summary": summary[:600], "url": url, "author": author,
            "image_url": image if image and http_url(image) else None, "published_at": _date(published)}


def parse_rss(text, *, base_url=""):
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        root = ET.fromstring(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text))
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    items = []
    entries = root.findall("./channel/item") + root.findall("./entry")
    skipped = 0
    for entry in entries:
        link = next((value for node in entry.findall("link") if node.get("rel", "alternate") == "alternate"
                     and (value := (node.get("href") or node.text or "").strip())), "")
        if not link:
            skipped += 1
            continue
        summary = ""
        for field in ("description", "summary", "content", "encoded"):
            node = entry.find(field)
            if node is not None:
                summary = (node.text or "") + "".join(ET.tostring(child, encoding="unicode") for child in node)
                if summary.strip():
                    break
        images = net.html_tree(summary).find_all("img", attrs={"src": None})
        author = entry.findtext("author/name") or entry.findtext("author") or entry.findtext("creator")
        item = _news("jiqizhixin", entry.findtext("guid") or entry.findtext("id"),
                     net.strip_html(entry.findtext("title", "")), net.strip_html(summary), urljoin(base_url, link),
                     author.strip() if author else None,
                     urljoin(base_url, images[0].attrs["src"]) if images else None,
                     entry.findtext("pubDate") or entry.findtext("published") or entry.findtext("updated"))
        if item is not None:
            items.append(item)
        else:
            skipped += 1
    return net.ParsedItems({row["id"]: row for row in items}.values(), skipped=skipped)


def parse_telegram(text):
    items = []
    skipped = 0
    for node in net.html_tree(text).find_all("div", "tgme_widget_message", {"data-post": None}):
        post = node.attrs["data-post"]
        if not re.fullmatch(r"[A-Za-z0-9_]+/\d+", post):
            skipped += 1
            continue
        messages = node.find_all("div", "tgme_widget_message_text")
        if not messages:
            skipped += 1
            continue
        lines = [" ".join(line.split()) for line in messages[0].text().splitlines() if line.strip()]
        if not lines:
            skipped += 1
            continue
        dates = node.find_all("time", attrs={"datetime": None})
        photos = node.find_all("a", "tgme_widget_message_photo_wrap")
        photo = re.search(r"""url\(\s*['"]?([^'")]+)""", photos[0].attrs.get("style", "")) if photos else None
        row = _news("zaihua", post, lines[0][:80], " ".join(lines[1:]) or lines[0],
                    "https://t.me/" + post, None, photo[1] if photo else None,
                    dates[0].attrs["datetime"] if dates else None)
        items.append(row)
    return net.ParsedItems({row["id"]: row for row in items}.values(), skipped=skipped)


class YamlSubsetError(ValueError):
    pass


def _inline(text, separator):
    # Scan quoted scalars and YAML's doubled single quote escape.
    parts, start, i, quote = [], 0, 0, None
    while i < len(text):
        char = text[i]
        if quote == '"' and char == "\\":
            i += 2
            continue
        if quote and char == quote:
            if quote == "'" and text[i:i + 2] == "''":
                i += 2
                continue
            quote = None
        elif not quote and char in "\"'" and (i == 0 or text[i - 1] in " [:,"):
            # Quotes in bare prose are allowed; open only at the start of a scalar.
            prefix = text[start:i].strip()
            if not prefix or prefix.endswith((":", "[")):
                quote = char
        elif not quote and char == separator:
            if separator != "#" or i == 0 or text[i - 1].isspace():
                parts.append(text[start:i])
                if separator == "#":
                    return parts
                start = i + 1
        i += 1
    if quote:
        raise YamlSubsetError("Unclosed quoted scalar")
    parts.append(text[start:])
    return parts


def _scalar(text):
    text = text.strip()
    if not text:
        raise YamlSubsetError("Missing scalar")
    if text.startswith("'"):
        if not re.fullmatch(r"'(?:[^']|'')*'", text):
            raise YamlSubsetError("Invalid single-quoted scalar")
        return text[1:-1].replace("''", "'")
    if text.startswith('"'):
        try:
            result = json.loads(text)
            if isinstance(result, str):
                return result
        except ValueError:
            pass
        raise YamlSubsetError("Invalid double-quoted scalar")
    if text.startswith("["):
        if not text.endswith("]"):
            raise YamlSubsetError("Unclosed inline list")
        inner = text[1:-1].strip()
        return [_scalar(part) for part in _inline(inner, ",")] if inner else []
    if text[0] in "{}|>&*!%@{}" or text.startswith(("- ", "? ", "---", "...")) or re.search(r":(?:\s|$)", text):
        raise YamlSubsetError("Unsupported YAML syntax")
    return int(text) if re.fullmatch(r"[+-]?\d+", text) else text


def parse_ccfddl_yaml(text):
    rows = []
    for raw in text.lstrip("\ufeff").splitlines():
        if "\t" in raw[:len(raw) - len(raw.lstrip())]:
            raise YamlSubsetError("Tab indentation is unsupported")
        line = _inline(raw, "#")[0].rstrip()
        if line.strip():
            indent = len(line) - len(line.lstrip(" "))
            value = line[indent:]
            if value == "-" or value.startswith("- "):
                rows.append((indent, "-"))
                if value != "-":
                    item = value[1:].lstrip()
                    rows.append((indent + len(value) - len(item), item))
            else:
                rows.append((indent, value))
    if not rows:
        return []

    def block(index, depth):
        if depth > 20:
            raise YamlSubsetError("Nesting exceeds limit")
        indent, first = rows[index]
        sequence = first == "-"
        result = [] if sequence else {}
        while index < len(rows) and rows[index][0] == indent:
            value = rows[index][1]
            index += 1
            nested = index < len(rows) and (rows[index][0] > indent or
                      not sequence and rows[index] == (indent, "-"))
            if sequence:
                if value != "-" or not nested:
                    raise YamlSubsetError("Invalid sequence item")
                next_value = rows[index][1]
                if next_value == "-" or re.match(r"^[\w-]+:(?:\s|$)", next_value):
                    item, index = block(index, depth + 1)
                else:
                    item, index = _scalar(next_value), index + 1
                result.append(item)
                continue
            match = re.fullmatch(r"([\w-]+):(?:[ ]+(.*))?", value)
            if not match:
                if value == "-":
                    return result, index - 1
                raise YamlSubsetError("Expected a block mapping")
            key, scalar = match.groups()
            if key in result:
                raise YamlSubsetError("Duplicate YAML key")
            if scalar is None and nested:
                result[key], index = block(index, depth + 1)
            elif scalar is not None:
                result[key] = _scalar(scalar)
            else:
                result[key] = None
        return result, index

    result, end = block(0, 0)
    if end != len(rows) or not isinstance(result, list) or not all(isinstance(item, dict) for item in result):
        raise YamlSubsetError("Expected a list of conference mappings")
    return result


def deadline_utc(value, label):
    if not isinstance(value, str) or not isinstance(label, str):
        return None
    zone = label.strip().casefold()
    offset = {"aoe": -720, "utc": 0, "gmt": 0, "china standard time": 480}.get(zone)
    if offset is None:
        match = re.fullmatch(r"(?:utc|gmt)([+-])(\d{1,2})(?::([0-5]\d))?", zone)
        if not match:
            return None
        offset = (60 * int(match[2]) + int(match[3] or 0)) * (-1 if match[1] == "-" else 1)
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return storage.iso_utc(moment if moment.tzinfo else moment.replace(tzinfo=timezone(timedelta(minutes=offset))))
    except (ValueError, OverflowError):
        return None


def deadline_rows(conf_key, document, *, min_year=None):
    year_floor = min_year if min_year is not None else datetime.now().year - 1
    rows = []
    skipped = 0
    for group in document:
        if not isinstance(group.get("rank"), dict):
            continue
        rank = group["rank"].get("ccf")
        # The IJCAI upstream file still carries the previous CCF rank.
        if rank != "A" and not (conf_key == "ijcai" and group.get("title") == "IJCAI" and rank == "B"):
            continue
        if not isinstance(group.get("confs"), list):
            raise YamlSubsetError("Missing conference editions")
        for edition in group["confs"]:
            if not isinstance(edition, dict) or type(edition.get("year")) is not int or edition["year"] < year_floor:
                continue
            year = edition["year"]
            link = edition.get("link")
            label = edition.get("timezone")
            if not isinstance(label, str):
                label = "Unknown"
            timeline = edition.get("timeline")
            if not isinstance(timeline, list):
                skipped += 1
                continue
            for idx, entry in enumerate(timeline):
                if not isinstance(entry, dict) or not isinstance(entry.get("deadline"), str):
                    skipped += 1
                    continue
                abstract = entry.get("abstract_deadline")
                abstract = abstract if isinstance(abstract, str) else None
                row = {
                    "id": f"{conf_key}-{year}-{idx}", "conf_key": conf_key, "conf_title": group.get("title"),
                    "conf_full_name": group.get("description"), "year": year, "round_label": entry.get("comment"),
                    "abstract_deadline_utc": deadline_utc(abstract, label),
                    "deadline_utc": deadline_utc(entry["deadline"], label),
                    "original_abstract_text": abstract, "original_deadline_text": entry["deadline"],
                    "original_timezone": label, "conf_dates": edition.get("date"), "place": edition.get("place"),
                    "link": link if isinstance(link, str) and http_url(link) else None, "dblp": group.get("dblp"),
                    "ccf_rank": "A", "category": group.get("sub"),
                }
                if isinstance(row["conf_title"], str):
                    for field in ("conf_full_name", "round_label", "conf_dates", "place", "dblp", "category"):
                        value = row[field]
                        row[field] = str(value) if value is not None else None
                    rows.append(row)
                else:
                    skipped += 1
    return net.ParsedItems(rows, skipped=skipped)


def load_seeds():
    db = storage.hub_db()
    now = storage.now_iso()
    with storage.tx(db):
        for dataset, timestamp in (("news", "fetched_at"), ("deadlines", "updated_at")):
            for row in storage.seed(dataset):
                key = row["source"] if dataset == "news" else row["conf_key"]
                source = key if dataset == "news" else "ccfddl:" + key
                if not storage.source_state_get(source, db)["last_success_at"]:
                    storage.upsert(db, dataset, dict(row, **{timestamp: now}, source_mode="seed"), skip=True)


def load_demo():
    now = storage.now_iso()
    for dataset, timestamp in (("news", "fetched_at"), ("deadlines", "updated_at")):
        storage.load_display_table(dataset, (dict(row, **{timestamp: now}, source_mode="seed")
                                             for row in storage.seed(dataset)))


def _refresh_one(source, table, key, field, options, parse, *, replace):
    db = storage.hub_db()
    state = storage.source_state_get(source, db)
    existing = db.execute(f"SELECT count(*) FROM {table} WHERE {field}=? AND source_mode<>'seed'", (key,)).fetchone()[0]
    error = "No upstream URL configured"
    for url, allow_private in options:
        try:
            response, fingerprint = net.fetch_snapshot(url, state, available=existing > 0, allow_private=allow_private)
            rows = parse(response) if response.status != 304 else None
            if rows == []:
                raise ValueError("Upstream contained no valid items")
        except (ValueError, OSError, ET.ParseError, KeyError, TypeError) as exc:
            error = redact(str(exc))[:240]
            continue
        now = storage.now_iso()
        with storage.tx(db):
            if rows is None:
                db.execute(f"UPDATE {table} SET source_mode='live' WHERE {field}=? AND source_mode='cached'", (key,))
            else:
                if replace:
                    db.execute(f"DELETE FROM {table} WHERE {field}=?", (key,))
                else:
                    db.execute(f"DELETE FROM {table} WHERE {field}=? AND source_mode='seed'", (key,))
                for row in rows:
                    col = "fetched_at" if table == "news" else "updated_at"
                    storage.upsert(db, table, dict(row, **{col: now}, source_mode="live"))
                if not replace:
                    db.execute(f"UPDATE {table} SET source_mode='live' WHERE {field}=? AND source_mode='cached'", (key,))
            count = state["item_count"] if rows is None else len(rows)
            storage.source_state_set(source, db, **net.success_fields(response, fingerprint, now, count))
        return dict(storage.source_state_get(source, db), parse_skipped=getattr(rows, "skipped", 0))
    mode = "cached" if existing else "seed"
    with storage.tx(db):
        db.execute(f"UPDATE {table} SET source_mode='cached' WHERE {field}=? AND source_mode='live'", (key,))
        storage.source_state_set(source, db, source_mode=mode, last_attempt_at=storage.now_iso(),
                                 last_error=error, consecutive_failures=state["consecutive_failures"] + 1)
    if mode == "seed":
        load_seeds()
    return storage.source_state_get(source, db)


def refresh_news(job=None, cfg=None, *, sources=None):
    cfg = cfg or Config(jiqizhixin_rss_url=os.environ.get("RH_JIQIZHIXIN_RSS_URL", DEFAULT_JIQIZHIXIN_RSS),
                        rss_relay=tuple(x.strip() for x in os.environ.get("RH_RSS_RELAY", "").split(",") if x.strip()),
                        tg_base=os.environ.get("RH_TG_BASE", Config.tg_base),
                        zaihua_tg_channel=os.environ.get("RH_ZAIHUA_TG_CHANNEL", Config.zaihua_tg_channel))
    tg_url = cfg.tg_base.rstrip("/") + "/" + cfg.zaihua_tg_channel

    def telegram(response):
        rows = parse_telegram(response.text())
        if rows and not storage.source_state_get("zaihua")["last_success_at"]:
            smallest = min(int(item["url"].rsplit("/", 1)[1]) for item in rows)
            try:
                older = net.fetch(tg_url + f"?before={smallest}", allow_private=cfg.tg_base != Config.tg_base, retries=0)
                additional = parse_telegram(older.text())
                rows = net.ParsedItems({row["id"]: row for row in [*rows, *additional]}.values(),
                                       skipped=rows.skipped + additional.skipped)
            except (OSError, ValueError):
                pass
        return rows

    options = {
        "jiqizhixin": ([(cfg.jiqizhixin_rss_url, cfg.jiqizhixin_rss_url != DEFAULT_JIQIZHIXIN_RSS),
                       *((url, True) for url in cfg.rss_relay)], lambda r: parse_rss(r.text(), base_url=r.url)),
        "zaihua": ([(tg_url, cfg.tg_base != Config.tg_base)], telegram),
    }
    result = {}
    for source in sources or NEWS_LABELS:
        urls, parser = options[source]
        state = _refresh_one(source, "news", source, "source", urls, parser, replace=False)
        result[source] = {field: state.get(field, 0) for field in ("item_count", "source_mode", "parse_skipped")}
    return {"sources": result}


def refresh_deadlines(job=None, cfg=None, *, conferences=None):
    base = cfg.ccfddl_base if cfg else os.environ.get("RH_CCFDDL_BASE", Config.ccfddl_base)
    result = {}
    for conf in conferences or CONFERENCES:
        path = CONFERENCES[conf]
        url = base.rstrip("/") + "/" + path + ".yml"
        state = _refresh_one("ccfddl:" + conf, "deadlines", conf, "conf_key",
                             [(url, base != Config.ccfddl_base)],
                             lambda response: deadline_rows(conf, parse_ccfddl_yaml(response.text())), replace=True)
        result[conf] = {field: state.get(field, 0) for field in ("item_count", "source_mode", "parse_skipped")}
    return {"sources": result}


def list_news(*, source=(), q="", since=None, limit=50, offset=0):
    sources = source or NEWS_LABELS
    where = ["source IN (" + ",".join("?" for _ in sources) + ")"]
    args = list(sources)
    if q:
        where.append(r"(casefold(title) LIKE ? ESCAPE '\' OR casefold(summary) LIKE ? ESCAPE '\')")
        args.extend([storage.like_term(q)] * 2)
    if since:
        when = _date(since)
        if when is None:
            raise storage.invalid("since", "expected ISO datetime")
        where.append("published_at>=?")
        args.append(when)
    rows, paging = storage.page(storage.hub_db(), storage.display_table("news"), where, args,
                                "published_at DESC, id", limit, offset)
    items = [dict(row, source_label=NEWS_LABELS[row["source"]]) for row in rows]
    blocks = {name: storage.source_block(name, 60 * settings().get("news.refresh_minutes")) for name in sources}
    return {"items": items, **paging, **storage.aggregate_sources(blocks.values(), items), "sources": blocks}


def list_deadlines(*, conf=(), include_past=False, limit=50):
    now = datetime.now(timezone.utc)
    conferences = conf or CONFERENCES
    where = ["conf_key IN (" + ",".join("?" for _ in conferences) + ")"]
    args = list(conferences)
    if not include_past:
        where.append("(deadline_utc IS NULL OR deadline_utc>=?)")
        args.append(storage.iso_utc(now - timedelta(days=7)))
    rows, _ = storage.page(storage.hub_db(), storage.display_table("deadlines"), where, args,
                           "deadline_utc IS NULL, deadline_utc, id", limit)
    items = []
    for row in rows:
        deadline = row["deadline_utc"]
        seconds = int((datetime.fromisoformat(deadline[:-1] + "+00:00") - now).total_seconds()) if deadline else None
        urgency = "ok"
        if seconds is not None:
            urgency = "past" if seconds <= 0 else "critical" if seconds < 172800 else "warning" if seconds < 604800 else "ok"
        items.append(dict(row, seconds_left=seconds, urgency=urgency))
    blocks = (storage.source_block("ccfddl:" + key, 43200) for key in conferences)
    return {"items": items, **storage.aggregate_sources(blocks, items), "conferences": list(CONFERENCES)}
