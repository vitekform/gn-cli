#!/usr/bin/env python3
"""Removed features: `gn home` says so by itself, and so does any call the server answers with
`feature_removed`.

    python3 tests/test_removed.py --binary build/gn-cli -v

Nothing leaves 127.0.0.1.
"""
import argparse
import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.requests.append(self.path)
        status, body = self.server.answer
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_POST = do_GET


class RemovedTests(unittest.TestCase):
    binary = ''

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.requests = []
        self.server.answer = (410, {'error': 'feature_removed', 'message': 'Feature Removed'})
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def gn(self, *args, accept_terms=True):
        env = dict(os.environ, GN_CLI_CONFIG_DIR=self.temp.name, CI='true')
        for name in ('GN_TOKEN', 'GN_ACCEPT_TERMS'):
            env.pop(name, None)
        if accept_terms:
            env['GN_ACCEPT_TERMS'] = '1'
        return subprocess.run([self.binary, *args], env=env, capture_output=True, text=True, timeout=30)

    def call(self, *args):
        return self.gn('--no-unicode', '--no-color', '--noninteractive', '--api-url',
                       'http://127.0.0.1:%d' % self.server.server_port, '--token', 'gnc_test', *args)

    def test_home_says_so_without_login_terms_or_request(self):
        for args in (['home'], ['smarthome'], ['home', 'rooms'], ['home', 'room', 'kitchen', '21.5'],
                     ['home', 'config', 'a1b2', 'room=kitchen'], ['home', 'fun', 'a1b2', 'on']):
            r = self.gn(*args, accept_terms=False)
            self.assertEqual(1, r.returncode, args)
            self.assertIn('Feature Removed', r.stderr, args)
        self.call('home', 'poll')
        self.assertEqual([], self.server.requests)

    def test_server_says_feature_removed(self):
        r = self.call('s3', 'providers')
        self.assertEqual(1, r.returncode)
        self.assertIn('Feature Removed', r.stderr)
        self.assertNotIn('The server said no', r.stderr)

    def test_another_410_is_reported_as_before(self):
        self.server.answer = (410, {'status': 410, 'message': 'This share link has expired'})
        r = self.call('s3', 'providers')
        self.assertIn('The server said no: This share link has expired', r.stderr)

    def test_not_offered_by_help_or_completion(self):
        self.assertNotIn('mart home', self.gn('--help').stdout)
        self.assertEqual('', self.gn('__complete', '--', 'hom').stdout.strip())
        self.assertNotIn('smarthome', self.gn('__complete', 'token', 'create', '--scope', '--', 's').stdout)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary', required=True)
    args, rest = parser.parse_known_args()
    RemovedTests.binary = str(Path(args.binary).resolve())
    unittest.main(argv=[__file__, *rest])
