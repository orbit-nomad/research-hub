from __future__ import annotations

import hashlib
import re
from uuid import uuid4

from .config import http_url
from .storage import (APIError, decoded_row, dumps, hub_db, ideas_db, invalid, iso_utc, like_term, not_found,
                      now_iso, page, tx)


EDITABLE = ("title", "body", "tags_json", "status", "pinned")
STATUSES = ("seed", "validating", "experimenting", "archived")


def _public(row):
    result = decoded_row(row)
    result.pop("original_hash", None)
    result["pinned"] = bool(result["pinned"])
    return result


def _get(db, idea_id):
    row = db.execute("SELECT * FROM ideas WHERE id=?", (idea_id,)).fetchone()
    if row is None:
        raise not_found("Idea not found")
    return row


def get_idea(idea_id):
    return _public(_get(ideas_db(), idea_id))


def _version(row):
    obj = _public(row)
    obj.pop("id", None)
    obj.pop("idea_id", None)
    return obj


def _get_version(db, idea_id, revision):
    row = db.execute("SELECT * FROM idea_versions WHERE idea_id=? AND revision=?", (idea_id, revision)).fetchone()
    if row is None:
        raise not_found("Idea version not found")
    return row


def get_version(idea_id, revision):
    return _version(_get_version(ideas_db(), idea_id, revision))


def list_versions(idea_id, limit=50, offset=0):
    db = ideas_db()
    _get(db, idea_id)
    rows, paging = page(db, "idea_versions", ["idea_id=?"], [idea_id], "revision DESC", limit, offset)
    return {"items": [_version(row) for row in rows], **paging}


def list_ideas(*, status=(), q="", paper_id=None, tag=None, origin_type=None, include_deleted=False,
               limit=50, offset=0, after_change=None, updated_since=None):
    db = ideas_db()
    if after_change is not None:
        sql = """SELECT ideas.*, v.id AS change_id FROM idea_versions v JOIN ideas
                 ON ideas.id=v.idea_id AND ideas.revision=v.revision
                 WHERE v.id>? ORDER BY v.id LIMIT ?"""
        rows = db.execute(sql, (after_change, limit + 1)).fetchall()
        items = [_public(row) for row in rows[:limit]]
        cursor = items[-1]["change_id"] if items else after_change
        for item in items:
            item.pop("change_id")
        return {"items": items, "next_change": str(cursor), "has_more": len(rows) > limit}
    where, args = [], []
    if not include_deleted and updated_since is None:
        where.append("deleted_at IS NULL")
    if updated_since is not None:
        try:
            since = iso_utc(updated_since)
        except (TypeError, ValueError, OverflowError):
            raise invalid("updated_since", "expected ISO datetime") from None
        where.append("updated_at>=?")
        args.append(since)
    if status:
        where.append("status IN (" + ",".join("?" for _ in status) + ")")
        args.extend(status)
    for key, value in (("paper_id", paper_id), ("origin_type", origin_type)):
        if value is not None:
            where.append(key + "=?")
            args.append(value)
    if tag is not None:
        where.append("has_tag(tags_json,?)=1")
        args.append(tag.casefold())
    if q:
        where.append(r"(casefold(title) LIKE ? ESCAPE '\' OR casefold(body) LIKE ? ESCAPE '\')")
        args.extend([like_term(q)] * 2)
    rows, paging = page(db, "ideas", where, args, "pinned DESC, updated_at DESC, id DESC", limit, offset)
    return {"items": [_public(row) for row in rows], **paging, "server_time": now_iso()}


def _append(db, row, kind, restored_from=None, device_id=None):
    db.execute(
        """INSERT INTO idea_versions(idea_id,revision,title,body,tags_json,status,pinned,deleted_at,
           change_kind,restored_from,device_id,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (row["id"], row["revision"], *(row[key] for key in EDITABLE), row["deleted_at"], kind,
         restored_from, device_id, row["updated_at"]),
    )


def _string(body, key, limit, *, minimum=0):
    value = body[key]
    if not isinstance(value, str) or "\0" in value or not minimum <= len(value) <= limit:
        raise invalid(key, f"expected {minimum}–{limit} characters")
    if minimum and not value.strip():
        raise invalid(key, "must contain visible text")
    return value


def _changes(body):
    fields = {key: _string(body, key, bound, minimum=minimum)
              for key, bound, minimum in (("title", 200, 1), ("body", 100000, 0)) if key in body}
    if "tags" in body:
        tags = body["tags"]
        if not isinstance(tags, list) or len(tags) > 20 or any(
                not isinstance(tag, str) or not 1 <= len(tag.strip()) <= 32 or len(tag) > 32 or "\0" in tag for tag in tags):
            raise invalid("tags", "expected up to 20 nonempty strings of at most 32 characters")
        fields["tags_json"] = dumps(tags)
    if "status" in body:
        if body["status"] not in STATUSES:
            raise invalid("status", "unknown idea status")
        fields["status"] = body["status"]
    if "pinned" in body:
        if type(body["pinned"]) is not bool:
            raise invalid("pinned", "expected boolean")
        fields["pinned"] = int(body["pinned"])
    return fields


def _only(body, fields):
    for key in body.keys() - set(fields.split()):
        raise invalid(key, "unknown or immutable field")


def _device(body):
    return _string(body, "device_id", 128, minimum=1) if "device_id" in body else None


def _digest(excerpt):
    return hashlib.sha256(" ".join(excerpt.split()).encode()).hexdigest()


def _insert(db, fields, kind, device_id=None):
    now = now_iso()
    record = dict(fields, uid=uuid4().hex, created_at=now, updated_at=now, updated_by_device=device_id)
    binds = ",".join("?" for _ in record)
    suffix = (" ON CONFLICT(paper_id, original_hash) WHERE origin_type='paper_followup' DO NOTHING"
              if kind == "auto_sync" else "")
    cursor = db.execute(f"INSERT INTO ideas ({','.join(record)}) VALUES ({binds}){suffix}", tuple(record.values()))
    if cursor.rowcount == 0:
        return None
    row = _get(db, cursor.lastrowid)
    _append(db, row, kind, device_id=device_id)
    return _public(row)


def create_idea(body):
    _only(body, "title body tags status pinned origin_type original_excerpt source_url device_id")
    if "title" not in body:
        raise invalid("title", "required")
    origin = body.get("origin_type", "manual")
    if origin not in ("manual", "news"):
        raise invalid("origin_type", "expected manual or news")
    fields = dict(_changes(body), origin_type=origin)
    for key in ("original_excerpt", "source_url"):
        if key in body and origin != "news":
            raise invalid(key, "available for news ideas")
    if "original_excerpt" in body:
        fields["original_excerpt"] = _string(body, "original_excerpt", 100000)
        fields["original_hash"] = _digest(fields["original_excerpt"])
    if "source_url" in body:
        value = _string(body, "source_url", 4096, minimum=1)
        if not http_url(value):
            raise invalid("source_url", "expected HTTP(S) URL")
        fields["source_url"] = value
    device_id = _device(body)
    with tx(ideas_db()) as db:
        return _insert(db, fields, "create", device_id)


def mutate_idea(idea_id, body, kind="edit"):
    allowed = {"edit": "title body tags status pinned", "delete": "", "undelete": "", "restore": "revision"}
    _only(body, allowed[kind] + " base_revision device_id")
    base = body.get("base_revision")
    if type(base) is not int or not 1 <= base <= 2**63 - 1:
        raise invalid("base_revision", "required positive integer")
    device_id = _device(body)
    with tx(ideas_db()) as db:
        current = _get(db, idea_id)
        if base != current["revision"]:
            raise APIError(409, "revision_conflict", "Idea has a newer revision", {"current": _public(current)})
        restored_from = None
        if kind == "edit":
            fields = _changes(body)
        elif kind == "restore":
            restored_from = body.get("revision")
            if type(restored_from) is not int or not 1 <= restored_from <= 2**63 - 1:
                raise invalid("revision", "required positive integer")
            old = _get_version(db, idea_id, restored_from)
            fields = {key: old[key] for key in EDITABLE}
        else:
            if (kind == "delete") == bool(current["deleted_at"]):
                return _public(current)
            fields = {"deleted_at": now_iso() if kind == "delete" else None}
        fields.update(revision=base + 1, updated_at=now_iso(), updated_by_device=device_id)
        db.execute("UPDATE ideas SET " + ",".join(field + "=?" for field in fields) + " WHERE id=?",
                   (*fields.values(), idea_id))
        row = _get(db, idea_id)
        _append(db, row, kind, restored_from, device_id)
        return _public(row)


def sync_from_reading(paper, reading):
    section = next((part["markdown"] for part in reading["sections"] if part["index"] == 13), "")
    headings = list(re.finditer(r"^###\s+([^\n]+)", section, re.M))
    if headings:
        excerpts = [(h[1].strip(), section[h.start():headings[i + 1].start() if i + 1 < len(headings) else len(section)])
                    for i, h in enumerate(headings)]
    else:
        excerpts = [(paper["title"], section)] if section.strip() else []
    created = []
    with tx(ideas_db()) as db:
        for title, excerpt in excerpts:
            item = _insert(db, {
                "origin_type": "paper_followup", "original_excerpt": excerpt, "original_hash": _digest(excerpt),
                "paper_id": paper["id"], "paper_title": paper["title"], "venue": paper["venue"],
                "venue_year": paper["venue_year"], "distinction": paper["distinction"], "paper_url": paper["arxiv_url"],
                "reading_version": reading["version"], "title": title[:120], "body": excerpt,
                "tags_json": dumps([*paper.get("topics", []), paper["venue"]]),
            }, "auto_sync")
            if item is not None:
                created.append(item)
    return {"created": len(created), "skipped_existing": len(excerpts) - len(created), "ideas": created}


def sync_ready(paper_id=None, *, pending_only=False):
    db = hub_db()
    clause = " WHERE r.status='ready'"
    args = ()
    if paper_id is not None:
        if not db.execute("SELECT 1 FROM papers WHERE id=?", (paper_id,)).fetchone():
            raise not_found("Paper not found")
        clause += " AND r.paper_id=?"
        args = (paper_id,)
    if pending_only:
        clause += " AND EXISTS (SELECT 1 FROM reading_idea_sync s WHERE s.paper_id=r.paper_id AND s.reading_version=r.version)"
    result = {"created": 0, "skipped_existing": 0, "ideas": []}
    for row in db.execute("SELECT r.* FROM readings r" + clause, args).fetchall():
        paper = db.execute("SELECT * FROM papers WHERE id=?", (row["paper_id"],)).fetchone()
        if not paper:
            continue
        sync = sync_from_reading(decoded_row(paper), decoded_row(row))
        result["created"] += sync["created"]
        result["skipped_existing"] += sync["skipped_existing"]
        result["ideas"].extend(sync["ideas"])
        with tx(db):
            db.execute("DELETE FROM reading_idea_sync WHERE paper_id=? AND reading_version=?",
                       (row["paper_id"], row["version"]))
    return result
