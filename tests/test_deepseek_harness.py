from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from scripts import deepseek_runner


class MessagesFixture(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.calls.append((self.path, self.headers.get('X-API-Key'),
                                  json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
        chunks = [
            {'type': 'message_start', 'message': {'id': 'msg_test', 'type': 'message', 'role': 'assistant',
             'model': 'deepseek-v4-flash', 'content': [], 'stop_reason': None, 'stop_sequence': None,
             'usage': {'input_tokens': 10, 'output_tokens': 0}}},
            {'type': 'content_block_start', 'index': 0, 'content_block': {'type': 'text', 'text': ''}},
            {'type': 'content_block_delta', 'index': 0, 'delta': {'type': 'text_delta', 'text': 'fixture answer'}},
            {'type': 'content_block_stop', 'index': 0},
            {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn', 'stop_sequence': None},
             'usage': {'output_tokens': 3}},
            {'type': 'message_stop'},
        ]
        result = ''.join(f'event: {c["type"]}\ndata: {json.dumps(c)}\n\n' for c in chunks).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Content-Length', str(len(result)))
        self.end_headers()
        self.wfile.write(result)

    def log_message(self, *_args):
        pass


@unittest.skipUnless(deepseek_runner.available(), 'Optional official DeepSeek Harness SDK is not installed')
class DeepSeekHarnessTest(unittest.TestCase):
    def test_pinned_sdk_sends_text_without_tools_or_session_logs(self):
        with ThreadingHTTPServer(('127.0.0.1', 0), MessagesFixture) as server, TemporaryDirectory() as directory:
            server.calls = []
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                payload = {'model': 'deepseek-v4-flash', 'max_tokens': 100, 'system': 'Answer in text.',
                           'messages': [{'role': 'user', 'content': 'Say hi'}]}
                with patch.dict(os.environ, {'DEEPSEEK_API_KEY': 'test-api-key'}):
                    answer = deepseek_runner.run(payload, Path(directory), f'http://127.0.0.1:{server.server_port}/v1')
                self.assertEqual(answer, 'fixture answer')
                route, key, request = server.calls[0]
                self.assertEqual(route, '/v1/messages')
                self.assertEqual(key, 'test-api-key')
                self.assertFalse(request.get('tools'))
                self.assertNotIn('dsh_plugin_packages', request)
                self.assertFalse(any('session_log' in field for field in request))
            finally:
                server.shutdown()
                thread.join()
