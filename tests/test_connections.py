import os
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import ai_providers
from scripts import ai_quota
from scripts import hub_settings
from scripts import zotero_webdav_sync
from scripts import zotero_webdav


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

    def test_relay_accounts_route_custom_base_url_and_model(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
                'RESEARCH_HUB_DATA_DIR': directory}, clear=False):
            os.environ.pop('COMPATIBLE_BASE_URL', None)
            os.environ.pop('COMPATIBLE_MODEL', None)
            with self.assertRaises(ValueError):
                hub_settings.update_account('openai', 'add', label='Bad', secret='sk-1',
                                            base_url='http://relay.example.com/v1')
            comp_id = hub_settings.update_account(
                'compatible', 'add', label='OneAPI 中转', secret='sk-relay',
                base_url='https://relay.example.com/v1/', model='deepseek-r1')
            hub_settings.update_account('compatible', 'activate', account_id=comp_id)
            comp = next(row for row in ai_providers.providers() if row['id'] == 'compatible')
            self.assertTrue(comp['configured'])
            self.assertEqual(comp['base_url'], 'https://relay.example.com/v1')
            self.assertEqual(comp['model'], 'deepseek-r1')

            oa_id = hub_settings.update_account(
                'openai', 'add', label='OpenAI 中转', secret='sk-oa-relay',
                base_url='https://oa-relay.example.com/v1', model='gpt-4.1')
            hub_settings.update_account('openai', 'activate', account_id=oa_id)
            with patch.object(ai_providers, '_request', return_value=(
                    {'model': 'gpt-4.1', 'choices': [{'finish_reason': 'stop', 'message': {'content': 'ok'}}]},
                    {})) as req:
                res = ai_providers.generate('openai', [{'role': 'user', 'content': 'ping'}])
            self.assertEqual(res['text'], 'ok')
            self.assertEqual(req.call_args.args[1], 'https://oa-relay.example.com/v1/chat/completions')
            self.assertEqual(req.call_args.args[2]['model'], 'gpt-4.1')

            ant_id = hub_settings.update_account(
                'anthropic', 'add', label='Claude 中转', secret='sk-ant-relay',
                base_url='https://claude-relay.example.com', model='claude-sonnet-4-6')
            hub_settings.update_account('anthropic', 'activate', account_id=ant_id)
            with patch.object(ai_providers, '_request', return_value=(
                    {'model': 'claude-sonnet-4-6', 'stop_reason': 'end_turn',
                     'content': [{'type': 'text', 'text': 'claude ok'}]}, {})) as req:
                res = ai_providers.generate('anthropic', [{'role': 'user', 'content': 'ping'}])
            self.assertEqual(res['text'], 'claude ok')
            self.assertEqual(req.call_args.args[1], 'https://claude-relay.example.com/v1/messages')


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
