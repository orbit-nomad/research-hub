"""Check shared preference persistence and Zotero writes with fake responses."""
import os
import tempfile
import unittest
from unittest.mock import patch

from scripts import workbench_settings as settings
from scripts import zotero_bridge as zotero


class ZoteroSettingsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, {'RESEARCH_HUB_DATA_DIR': directory.name})
        environment.start()
        self.addCleanup(environment.stop)

    def test_preferences_persist_and_reject_invalid_updates(self):
        self.assertEqual(settings.paper_count(), 5)
        selected = dict(settings.DEFAULTS, paper_count=2, opacity=85, quota_display='remaining')
        self.assertEqual(settings.save_preferences(selected), selected)
        self.assertEqual(settings.preferences(), selected)
        for count in (0, 21, True, '2'):
            with self.assertRaises(ValueError):
                settings.save_preferences(dict(selected, paper_count=count))
        self.assertEqual(settings.paper_count(), 2)

    def test_verified_library_write_deduplicates(self):
        paper = {'id':'2611.39720', 'title':'A test result', 'date':'2026-11-29'}
        with patch.object(zotero, 'request', side_effect=[
            {'userID': 125, 'access': {'user': {'library': True, 'write': True}}},
            {'key':'ABCDEFGH'},
            [], {'successful': {'0': {'key':'PAPER123'}}},
            [{'key':'PAPER123', 'data': {'url':'https://arxiv.org/pdf/2611.39720v2'}}],
        ]) as calls, patch.object(zotero, 'authors_for', return_value=[
            {'creatorType':'author', 'lastName':'Liang', 'firstName':'Wolin'}
        ]):
            connected = zotero.configure({'key':'mock-zotero-key-123'.replace('-', ''), 'collection':'abcdefgh'})
            self.assertEqual(connected, {'configured':True, 'user_id':'125', 'collection':'ABCDEFGH'})
            self.assertFalse(zotero.save_paper(paper)['already'])
            self.assertTrue(zotero.save_paper(paper)['already'])
        write = calls.call_args_list[3].args
        self.assertEqual(write[1], '/users/125/items')
        self.assertEqual(write[2][0]['collections'], ['ABCDEFGH'])
        self.assertIn('PDF: https://arxiv.org/pdf/2611.39720', write[2][0]['extra'])
        self.assertEqual(len(write[3]), 32)
        self.assertFalse(zotero.configure({'disconnect':True})['configured'])

    def test_permissions_checked_before_saving(self):
        with patch.object(zotero, 'request', return_value={'userID':1, 'access':{'user':{'library':True}}}):
            with self.assertRaises(zotero.ZoteroError):
                zotero.configure({'key':'testzoteroapi123'})
        self.assertFalse(zotero.status()['configured'])
