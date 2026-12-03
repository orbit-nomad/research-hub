"""Storage migrations, Idea Bank immutability, optimistic revisions and sync cursors."""

from __future__ import annotations

import os
import sqlite3
import stat
import unittest

from tests.helpers import StorageSandbox

from server import ideas, storage


class StorageMigrationTests(unittest.TestCase):
    def test_wal_layout_and_idea_triggers_exist(self):
        with StorageSandbox() as path:
            for table in ("ideas", "idea_versions"):
                db = storage.ideas_db()
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
                self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
                self.assertIsNotNone(db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())
            hub = storage.hub_db()
            self.assertEqual(hub.execute("PRAGMA user_version").fetchone()[0], 2)
            self.assertEqual(hub.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
            triggers = {row[0] for row in storage.ideas_db().execute(
                "SELECT name FROM sqlite_master WHERE type='trigger'")}
            self.assertEqual(triggers, {
                "trg_ideas_provenance_immutable", "trg_ideas_no_delete",
                "trg_idea_versions_no_update", "trg_idea_versions_no_delete",
            })
            for filename in ("research_hub.sqlite3", "ideas.sqlite3"):
                mode = stat.S_IMODE(os.stat(path / filename).st_mode)
                self.assertEqual(mode, 0o600, filename)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o700)


class IdeaImmutableTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = StorageSandbox()
        self.path = self.sandbox.__enter__()
        self.db = storage.ideas_db()

    def tearDown(self):
        self.sandbox.__exit__(None, None, None)

    def test_provenance_columns_are_database_immutable(self):
        idea = ideas.create_idea({"title": "Manual note", "body": "body", "origin_type": "manual"})
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE ideas SET original_excerpt='changed' WHERE id=?", (idea["id"],))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE ideas SET paper_id='2501.00001' WHERE id=?", (idea["id"],))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE ideas SET uid='other' WHERE id=?", (idea["id"],))
        # Editable working state is deliberately not covered by the trigger.
        with storage.tx(self.db):
            self.db.execute("UPDATE ideas SET title='Renamed' WHERE id=?", (idea["id"],))
        self.assertEqual(ideas.get_idea(idea["id"])["title"], "Renamed")

    def test_idea_bank_rows_cannot_be_deleted_or_versions_rewritten(self):
        idea = ideas.create_idea({"title": "T", "body": "B"})
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("DELETE FROM ideas WHERE id=?", (idea["id"],))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE idea_versions SET title='tampered' WHERE idea_id=?", (idea["id"],))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("DELETE FROM idea_versions WHERE idea_id=?", (idea["id"],))
        self.assertEqual(len(ideas.list_versions(idea["id"])["items"]), 1)


class IdeaRevisionTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = StorageSandbox()
        self.path = self.sandbox.__enter__()
        self.db = storage.ideas_db()

    def tearDown(self):
        self.sandbox.__exit__(None, None, None)

    def test_create_edit_revision_and_conflict(self):
        idea = ideas.create_idea({
            "title": "Initial", "body": "line", "tags": ["world-model"],
            "status": "seed", "pinned": True, "device_id": "dev-test",
        })
        self.assertEqual(idea["revision"], 1)
        versions = ideas.list_versions(idea["id"])["items"]
        self.assertEqual([(v["revision"], v["change_kind"]) for v in versions], [(1, "create")])

        edited = ideas.mutate_idea(idea["id"], {
            "base_revision": 1, "title": "Edited", "body": "line 2",
            "tags": ["embodied"], "status": "validating", "pinned": False,
            "device_id": "dev-test",
        })
        self.assertEqual(edited["revision"], 2)
        self.assertEqual(edited["title"], "Edited")
        self.assertEqual(edited["tags"], ["embodied"])
        self.assertFalse(edited["pinned"])
        versions = ideas.list_versions(idea["id"])["items"]
        self.assertEqual([(v["revision"], v["change_kind"]) for v in versions],
                         [(2, "edit"), (1, "create")])

        with self.assertRaises(storage.APIError) as raised:
            ideas.mutate_idea(idea["id"], {"base_revision": 1, "title": "stale"})
        self.assertEqual(raised.exception.status, 409)
        self.assertEqual(raised.exception.code, "revision_conflict")
        self.assertEqual(raised.exception.details["current"]["revision"], 2)
        self.assertEqual(raised.exception.details["current"]["title"], "Edited")

        # No partially-applied edit on conflict.
        self.assertEqual(ideas.get_idea(idea["id"])["revision"], 2)

    def test_restore_preserves_current_tombstone_and_pinned_state(self):
        idea = ideas.create_idea({"title": "v1", "body": "body v1", "pinned": True, "status": "seed"})
        second = ideas.mutate_idea(idea["id"], {
            "base_revision": 1, "title": "v2", "body": "body v2",
            "pinned": False, "status": "experimenting",
        })
        tomb = ideas.mutate_idea(idea["id"], {"base_revision": second["revision"]}, "delete")
        self.assertIsNotNone(tomb["deleted_at"])
        self.assertEqual(tomb["revision"], 3)

        restored = ideas.mutate_idea(idea["id"], {
            "revision": 1, "base_revision": 3, "device_id": "dev-restore",
        }, "restore")
        self.assertEqual(restored["revision"], 4)
        self.assertEqual(restored["title"], "v1")
        self.assertEqual(restored["body"], "body v1")
        self.assertTrue(restored["pinned"])
        self.assertEqual(restored["status"], "seed")
        self.assertIsNotNone(restored["deleted_at"], "restore must preserve the current tombstone")

        restored_version = ideas.get_version(idea["id"], 4)
        self.assertEqual(restored_version["change_kind"], "restore")
        self.assertEqual(restored_version["restored_from"], 1)

        # Tombstones are hidden by default and included on demand.
        listed = ideas.list_ideas()
        self.assertNotIn(idea["id"], [row["id"] for row in listed["items"]])
        self.assertEqual(ideas.list_ideas(include_deleted=True)["total"], 1)

        alive = ideas.mutate_idea(idea["id"], {"base_revision": 4}, "undelete")
        self.assertEqual(alive["revision"], 5)
        self.assertIsNone(alive["deleted_at"])
        self.assertEqual(ideas.get_version(idea["id"], 5)["change_kind"], "undelete")
        self.assertIn(idea["id"], [row["id"] for row in ideas.list_ideas()["items"]])

    def test_cursor_sync_and_updated_since(self):
        first = ideas.create_idea({"title": "one", "body": "body"})
        second = ideas.create_idea({"title": "two", "body": "body"})
        initial = ideas.list_ideas(after_change=0)
        self.assertEqual({row["id"] for row in initial["items"]}, {first["id"], second["id"]})
        cursor = int(initial["next_change"])
        self.assertFalse(initial["has_more"])

        ideas.mutate_idea(first["id"], {"base_revision": 1, "title": "one edited"})
        changed = ideas.list_ideas(after_change=cursor)
        self.assertEqual([row["id"] for row in changed["items"]], [first["id"]])
        self.assertEqual(changed["items"][0]["revision"], 2)
        self.assertGreater(int(changed["next_change"]), cursor)
        self.assertFalse(changed["has_more"])

        stamp = first["updated_at"]
        self.assertEqual(ideas.list_ideas(updated_since=stamp)["total"], 2)
        ideas.mutate_idea(second["id"], {"base_revision": 1, "title": "two edited"})
        self.assertEqual(ideas.list_ideas(updated_since=stamp)["total"], 2)

    def test_unknown_and_immutable_fields_rejected(self):
        idea = ideas.create_idea({"title": "T", "body": "B"})
        for payload in ({"base_revision": 1, "original_excerpt": "x"},
                        {"base_revision": 1, "uid": "nope"},
                        {"base_revision": 1, "unknown": True}):
            with self.assertRaises(storage.APIError) as raised:
                ideas.mutate_idea(idea["id"], payload)
            self.assertEqual(raised.exception.status, 400)
        with self.assertRaises(storage.APIError):
            ideas.create_idea({"title": "x", "original_excerpt": "not allowed for manual"})


if __name__ == "__main__":
    unittest.main()
