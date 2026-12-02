"""Regression tests for dashboard snapshots and durable state."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from threading import Barrier
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from scripts import hub_settings
from scripts import server
from scripts.experiments import backend
from scripts.ideas import list_ideas, save_idea, sync_papers


class BackendPollingTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.directory = Path(directory)
        self.enterContext(patch.dict(os.environ, {'RESEARCH_HUB_DATA_DIR': directory}))

    def test_dashboard_archives_snapshot_replaced_during_poll(self):
        paper = {'id': 'old', 'title': 'Paper One', 'summary': '## 13. Follow-up\nTest the assumption.'}
        path = self.directory / 'papers.json'
        path.write_text(json.dumps([paper]), encoding='utf-8')
        old_file = path.stat()
        real_read = server.read_feed

        def read_feed(name):
            result = real_read(name)
            if name == 'papers' and path.stat().st_ino == old_file.st_ino:
                replacement = path.with_suffix('.tmp')
                new_paper = dict(paper, id='new', title='Paper Two')
                replacement.write_text(json.dumps([new_paper]), encoding='utf-8')
                os.utime(replacement, ns=(old_file.st_atime_ns, old_file.st_mtime_ns))
                replacement.replace(path)
            return result

        with patch.object(server, 'read_feed', side_effect=read_feed):
            self.assertEqual(['old'], [item['id'] for item in server.dashboard()['ideas']])
            updated = server.dashboard()
        self.assertEqual({'old', 'new'}, {item['id'] for item in updated['ideas']})
        self.assertEqual(['new'], [item['id'] for item in updated['papers']])

    def test_settings_migrates_legacy_accounts_once_with_concurrent_readers(self):
        db_path = self.directory / 'assistant.sqlite3'
        with closing(sqlite3.connect(db_path)) as db, db:
            db.execute('''CREATE TABLE provider_accounts (
                id TEXT PRIMARY KEY, provider TEXT NOT NULL, label TEXT NOT NULL, secret TEXT NOT NULL
            )''')
            db.execute('INSERT INTO provider_accounts VALUES (?, ?, ?, ?)',
                       ('legacy', 'openai', 'Legacy', 'fixture-token'))
            db.execute('CREATE TABLE active_provider_accounts (provider TEXT PRIMARY KEY, account_id TEXT NOT NULL)')
            db.execute("INSERT INTO active_provider_accounts VALUES ('openai', 'legacy')")
        readers = Barrier(4, timeout=5)

        def list_providers(_):
            readers.wait()
            return hub_settings.provider_configuration()

        with ThreadPoolExecutor(max_workers=4) as pool:
            for active, keys in pool.map(list_providers, range(4)):
                self.assertEqual('legacy', active['openai']['id'])
                self.assertEqual('', active['openai']['base_url'])
                self.assertEqual('', active['openai']['model'])
                self.assertNotIn('secret', active['openai'])
                self.assertEqual(set(), keys)
        self.assertEqual('fixture-token', hub_settings.provider_account('openai')['secret'])

    def test_mixed_experiment_batch_commits_once_and_rolls_back_on_error(self):
        started = time.time() - 60
        run = {'id': str(uuid4()), 'name': 'Training', 'host': 'GpuHost', 'started': started}

        def event(seq, kind, value, seconds):
            return {'seq': seq, 'kind': kind, 'value': value, 'at': started + seconds}

        batch = [event(1, 'start', None, 0), event(2, 'log', 'epoch 1', 5),
                 event(3, 'progress', 40, 4), event(4, 'progress', 50, 3)]
        with closing(backend.database()) as db:
            statements = []
            db.set_trace_callback(statements.append)
            with db:
                self.assertEqual({'ack': 4}, backend.ingest(db, dict(run, events=batch)))
            self.assertEqual(1, sum(sql.startswith('UPDATE runs') for sql in statements))
            # A later invalid event also rolls back the host update from this batch.
            invalid = [event(5, 'heartbeat', {'gpus': []}, 6), event(6, 'log', 'failed batch', 7),
                       event(8, 'exit', 0, 8)]
            with self.assertRaises(backend.Invalid), db:
                backend.ingest(db, dict(run, events=invalid))
            self.assertEqual(0, db.execute('SELECT count(*) FROM hosts').fetchone()[0])
            finish = [batch[-1], event(5, 'log', 'epoch 2', 2), event(6, 'exit', 0, 1)]
            with db:
                self.assertEqual({'ack': 6}, backend.ingest(db, dict(run, events=finish)))
            statements.clear()
            with db:
                self.assertEqual({'ack': 6}, backend.ingest(db, dict(run, events=finish)))
            self.assertFalse(any(sql.startswith('UPDATE runs') for sql in statements))
            row = db.execute('SELECT updated, finished, progress, status, exit_code FROM runs').fetchone()
            self.assertEqual((started + 5, started + 1, 50, 'succeeded', 0), tuple(row))
            self.assertEqual(['epoch 1', 'epoch 2'], [
                row['text'] for row in db.execute('SELECT text FROM logs ORDER BY seq')
            ])

    def test_log_retention_skips_heartbeats_and_replays(self):
        started = time.time()
        run = {'id': str(uuid4()), 'name': 'Training', 'host': 'GpuHost', 'started': started}
        statements = []
        with closing(backend.database()) as db, patch.object(backend, 'MAX_LINES', 2), db:
            db.set_trace_callback(statements.append)

            def ingest(seq, kind, value):
                event = {'seq': seq, 'kind': kind, 'at': started, 'value': value}
                return backend.ingest(db, dict(run, events=[event]))['ack']

            self.assertEqual(1, ingest(1, 'start', None))
            self.assertEqual(2, ingest(2, 'log', 'first'))
            self.assertEqual(3, ingest(3, 'log', 'second'))
            statements.clear()
            self.assertEqual(4, ingest(4, 'heartbeat', {'gpus': []}))
            self.assertEqual(5, ingest(5, 'progress', 50))
            self.assertEqual(5, ingest(3, 'log', 'second'))
            self.assertFalse(any('DELETE FROM logs' in sql for sql in statements))
            self.assertEqual(6, ingest(6, 'log', 'third'))
            self.assertEqual(['second', 'third'], [
                row['text'] for row in db.execute('SELECT text FROM logs ORDER BY seq')
            ])

    def test_reimport_preserves_edits_and_accepts_next_valid_paper(self):
        with tempfile.TemporaryDirectory() as directory:
            paper = {'id': 'one', 'summary': '## 13. Follow-up\nOriginal'}
            sync_papers(directory, [paper])
            saved = save_idea(directory, {'id': 'one', 'version': 1, 'title': 'My title', 'body': 'My notes'})
            batch = [dict(paper, summary='## 13. Follow-up\nChanged'), None,
                     dict(paper, id='two', summary={}), dict(paper, id='two')]
            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(lambda _: sync_papers(directory, batch), range(3)))
            newest, edited = list_ideas(directory)
            self.assertEqual('two', newest['id'])
            self.assertEqual(saved, edited)
            self.assertEqual('Original', edited['source_body'])


if __name__ == '__main__':
    unittest.main()
