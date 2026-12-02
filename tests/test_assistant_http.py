"""Exercise dashboard authentication, the real compatible client and persistent quota observations."""
import base64
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import http.client
import json
import os
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

from scripts.server import Handler


class CompatibleFixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append((self.path, self.headers.get('Authorization'), body))
        result = json.dumps({'choices': [{'message': {'content': '已收到。'}, 'finish_reason': 'stop'}],
                             'model': 'integration-fixture'}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(result)))
        self.send_header('x-ratelimit-limit-requests', '100')
        self.send_header('x-ratelimit-remaining-requests', '82')
        self.end_headers()
        self.wfile.write(result)


class QuietHandler(Handler):
    def log_message(self, *args):
        pass


class AssistantHTTPTest(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        upstream = self.serve(CompatibleFixture)
        upstream.requests = []
        self.upstream = upstream
        data = self.stack.enter_context(tempfile.TemporaryDirectory())
        environment = dict(RESEARCH_HUB_DATA_DIR=data, RESEARCH_HUB_PASSWORD='unit-test',
                           COMPATIBLE_BASE_URL=f'http://127.0.0.1:{upstream.server_port}/v1',
                           COMPATIBLE_MODEL='integration-fixture', COMPATIBLE_API_KEY='')
        self.stack.enter_context(patch.dict(os.environ, environment))
        self.port = self.serve(QuietHandler).server_port

    def serve(self, cls):
        httpd = ThreadingHTTPServer(('127.0.0.1', 0), cls)
        thread = Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        def stop():
            httpd.shutdown()
            thread.join()
            httpd.server_close()
        self.stack.callback(stop)
        return httpd

    def request(self, path, body=None, authenticated=True, cross_site=False, headers=None):
        headers = {'Content-Type': 'application/json', 'X-Research-Hub': 'assistant', **(headers or {})}
        if authenticated:
            headers['Authorization'] = 'Basic ' + base64.b64encode(b'hub:unit-test').decode()
        if cross_site:
            headers['Sec-Fetch-Site'] = 'cross-site'
        client = http.client.HTTPConnection('127.0.0.1', self.port)
        try:
            client.request('GET' if body is None else 'POST', path, json.dumps(body) if body is not None else None, headers)
            response = client.getresponse()
            payload = response.read()
            return response.status, json.loads(payload) if payload else {}, response.headers
        finally:
            client.close()

    def test_chat_settings_and_observed_quota(self):
        credential = {'provider': 'compatible', 'key': 'local-test-key'}
        self.assertEqual(401, self.request('/api/ai/key', credential, authenticated=False)[0])
        self.assertEqual(403, self.request('/api/ai/key', credential, cross_site=True)[0])
        self.assertEqual(200, self.request('/api/ai/key', credential)[0])
        dashboard = self.request('/api/dashboard')[1]
        self.assertTrue(dashboard['ideas'])
        paper_id = dashboard['papers'][0]['id']
        chat = {'provider': 'compatible', 'paper': paper_id, 'message': '研究假设是什么？'}
        status, response, _ = self.request('/api/ai/chat', chat)
        self.assertEqual(200, status, response)
        path, auth, body = self.upstream.requests[0]
        self.assertEqual('/v1/chat/completions', path)
        self.assertEqual('Bearer local-test-key', auth)
        self.assertIn(dashboard['papers'][0]['title'], body['messages'][-1]['content'])
        self.assertEqual(response['turns'], self.request('/api/ai/history?provider=compatible&paper='+paper_id)[1]['turns'])
        self.assertEqual([], self.request('/api/ai/history?provider=compatible')[1]['turns'])
        quota = self.request('/api/ai/quota')[1]
        windows = next(p for p in quota['providers'] if p['id']=='compatible')['windows']
        self.assertEqual(82, windows[0]['remaining'])
        self.assertEqual(200, self.request('/api/ai/paper-provider', {'provider':'compatible'})[0])
        state = self.request('/api/ai/settings')[1]
        self.assertEqual('compatible', state['paper_provider'])
        self.assertNotIn(credential['key'], json.dumps(state))

    def test_dashboard_validates_etag_after_authentication_and_changes(self):
        path = '/api/dashboard'
        status, initial, headers = self.request(path)
        self.assertEqual(200, status)
        self.assertIn('updated_at', initial)
        conditional = {'If-None-Match': headers['ETag']}
        self.assertEqual(401, self.request(path, authenticated=False, headers=conditional)[0])
        status, body, headers = self.request(path, headers=conditional)
        self.assertEqual(304, status)
        self.assertEqual({}, body)
        self.assertEqual('Accept-Encoding', headers['Vary'])
        self.assertEqual(200, self.request('/api/ai/key', {
            'provider': 'compatible', 'key': 'local-test-key',
        })[0])
        status, updated, headers = self.request(path, headers=conditional)
        self.assertEqual(200, status)
        self.assertNotEqual(conditional['If-None-Match'], headers['ETag'])
        self.assertTrue(next(p for p in updated['quota'] if p['id'] == 'compatible')['configured'])


if __name__ == '__main__':
    unittest.main()
