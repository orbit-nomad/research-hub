import os
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import ai_providers
import ai_quota
import hub_settings
from scripts import zotero_webdav_sync
import zotero_webdav


class ProviderAccountsTest(unittest.TestCase):
    def test_switch_isolates_request_keys_quota_and_server_default(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
                'RESEARCH_HUB_DATA_DIR': directory, 'OPENAI_API_KEY': 'server-default'}):
            hub_settings.update_account('openai', 'add', label='Lab', secret='key-laboratory')
            hub_settings.update_account('openai', 'add', label='Personal', secret='key-personal')
            lab, personal = hub_settings.accounts('openai')
            hub_settings.update_account('openai', 'activate', account_id=lab['id'])

            def openai(model, key, messages, system, search):
                self.assertEqual(key, 'key-laboratory')
                ai_providers._observe('openai', 200, {'X-RateLimit-Remaining-Requests': '14'})
                return 'test answer', [], {}, {}, model

            with patch.object(ai_providers, '_openai', side_effect=openai):
                ai_providers.generate('openai', [{'role':'user','content':'what is this?'}])
            lab_quota = next(row for row in ai_quota.snapshot()['providers'] if row['id'] == 'openai')
            self.assertEqual(lab_quota['windows'][0]['remaining'], 14)
            self.assertEqual(lab_quota['account_label'], 'Lab')
            hub_settings.update_account('openai', 'activate', account_id=personal['id'])
            quota = next(row for row in ai_quota.snapshot()['providers'] if row['id'] == 'openai')
            self.assertEqual(quota['windows'], [])
            self.assertEqual(quota['account_label'], 'Personal')
            hub_settings.update_account('openai', 'remove', account_id=personal['id'])
            self.assertIsNone(hub_settings.provider_account('openai'))
            self.assertEqual(hub_settings.get_secret('OPENAI_API_KEY'), 'server-default')


class WebDAVTest(unittest.TestCase):
    paper = {'id': '2611.39720', 'title':'A paper title', 'date':'2026-11-29'}

    def test_webdav_put_and_duplicate(self):
        with patch.object(zotero_webdav, 'authors_for', return_value=[]), patch.object(zotero_webdav, 'request') as http:
            self.assertFalse(zotero_webdav.queue(self.paper)['already'])
            method, name, ris, headers = http.call_args.args
            self.assertEqual((method, name), ('PUT', '2611.39720.ris'))
            self.assertIn(b'TI  - A paper title', ris)
            self.assertEqual(headers['If-None-Match'], '*')
            http.side_effect = HTTPError('https://dav.example/inbox', 412, '', {}, None)
            self.assertTrue(zotero_webdav.queue(self.paper)['already'])

    def test_desktop_worker_imports_and_skips_existing_paper(self):
        with patch.object(zotero_webdav, 'authors_for', return_value=[]):
            ris = zotero_webdav.encode(self.paper, self.paper['id'])
        with patch.object(zotero_webdav_sync, 'file_names', return_value=['2611.39720.ris']), \
             patch.object(zotero_webdav_sync, 'request', return_value=ris), \
             patch.object(zotero_webdav_sync, 'local', side_effect=[
                 ({'libraryID': 1, 'editable': True}, 200), ([], 200), ([{'key':'ABCD1234'}], 201),
                 ({'libraryID': 1, 'editable': True}, 200),
                 ([{'data':{'url':'https://arxiv.org/abs/2611.39720'}}], 200),
             ]) as local:
            self.assertEqual(zotero_webdav_sync.import_inbox(), 1)
            self.assertEqual(zotero_webdav_sync.import_inbox(), 0)
            paths = [call.args[0] for call in local.call_args_list]
            self.assertEqual(sum(path.startswith('/connector/import') for path in paths), 1)
