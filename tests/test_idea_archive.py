from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest

from ideas import list_ideas, save_idea, sync_papers


class IdeaArchiveTest(unittest.TestCase):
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
