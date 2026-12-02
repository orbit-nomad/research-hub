import os
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from scripts import research_team

PROVIDERS = [{'id': name, 'configured': True} for name in ('openai', 'deepseek-harness', 'anthropic')]
PAYLOAD = {'provider': 'anthropic', 'roles': {'analyst': 'openai', 'reviewer': 'deepseek-harness'},
           'message': '检验假设', 'request_id': 'same-request'}


class ResearchTeamTest(unittest.TestCase):
    def test_parallel_roles_deduplicate_and_synthesize(self):
        barrier = threading.Barrier(2)
        calls = []

        def generate(provider, messages, system):
            calls.append(provider)
            prompt = messages[0]['content']
            if '综合负责人' in system:
                self.assertEqual(provider, 'anthropic')
                self.assertIn('独立分析', prompt)
                self.assertIn('独立评审', prompt)
                return {'text': '综合结果'}
            self.assertNotIn('独立分析', prompt)
            barrier.wait(timeout=3)
            return {'text': '独立分析' if '分析员' in system else '独立评审'}

        with tempfile.TemporaryDirectory() as data, patch.dict(os.environ, {'RESEARCH_HUB_DATA_DIR': data}), \
                patch('scripts.ai_providers.providers', return_value=PROVIDERS), patch('scripts.ai_providers.generate', side_effect=generate):
            first = research_team.launch(PAYLOAD, list)
            duplicate = research_team.launch(PAYLOAD, list)
            self.assertEqual(first['id'], duplicate['id'])
            for _ in range(70):
                result = research_team.read(first['id'])
                if result['status'] != 'running':
                    break
                time.sleep(.05)
            self.assertEqual('completed', result['status'], result)
            self.assertEqual('综合结果', result['answer'])
            self.assertCountEqual(calls, ['openai', 'deepseek-harness', 'anthropic'])
            self.assertEqual([result], research_team.recent(''))
