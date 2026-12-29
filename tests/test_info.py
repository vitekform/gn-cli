#!/usr/bin/env python3
"""`gn-cli me` against a local mock: a person's account and a service account's, by CLI token.

    python3 tests/test_info.py --binary build/gn-cli -v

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

TOKEN = {'id': 9, 'name': 'github', 'prefix': 'gnc_abcdefgh', 'expiresAt': None, 'expired': False}
SERVICE_SELF = {**TOKEN, 'userId': 77, 'kind': 'service', 'displayName': 'service:ci-publish', 'email': None}
SERVICE_ME = {'id': 77, 'kind': 'service', 'displayName': 'service:ci-publish', 'email': None, 'role': None,
              'roleHumanReadable': None, 'rolePermissionLevel': 0, 'customPermissionsEnabled': True,
              'allowedPages': ['releaseSystem'], 'permissions': [['rsys.project.app.*', '-rsys.project.app.edit']]}
PERSON_ME = {'id': 42, 'email': 'me@example.com', 'role': 'user', 'roleHumanReadable': 'User', 'rolePermissionLevel': 1,
             'customPermissionsEnabled': True, 'allowedPages': ['aiTTS']}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        answers = self.server.answers
        status, body = answers.get(self.path, (404, {'error': 'not_found'}))
        if self.headers.get('X-CLI-Token') != 'gnc_test':
            status, body = 401, {'error': 'invalid_cli_token'}
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class InfoTests(unittest.TestCase):
    binary = ''

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.answers = {}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def me(self, token, account=None, *extra):
        self.server.answers = {'/api/v2/cli-tokens/self': (200, token)}
        if account:
            self.server.answers['/api/v2/auth/me'] = (200, account)
        return self.run_me(*extra)

    def run_me(self, *extra):
        env = dict(os.environ, GN_CLI_CONFIG_DIR=self.temp.name, GN_ACCEPT_TERMS='1', CI='true')
        env.pop('GN_TOKEN', None)
        return subprocess.run([self.binary, '--no-unicode', '--no-color', '--noninteractive', '--api-url',
                               'http://127.0.0.1:%d' % self.server.server_port, '--token', 'gnc_test', *extra, 'me'],
                              env=env, capture_output=True, text=True, timeout=30)

    def test_service_account_with_account_read(self):
        r = self.me({**SERVICE_SELF, 'scopes': ['account:read', 'rsys:publish']}, SERVICE_ME)
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertRegex(r.stdout, r'Service account\s+ci-publish')
        self.assertRegex(r.stdout, r'User ID\s+77')
        self.assertIn('rsys.project.app.*', r.stdout)
        self.assertIn('-rsys.project.app.edit', r.stdout)
        for gone in ('Email', 'Role', 'Allowed pages', 'service:'):
            self.assertNotIn(gone, r.stdout)

    def test_service_account_without_account_read(self):
        r = self.me({**SERVICE_SELF, 'scopes': ['ci:runner']})
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertRegex(r.stdout, r'Service account\s+ci-publish')
        self.assertRegex(r.stdout, r'User ID\s+77')
        self.assertNotIn('Email', r.stdout)

    def test_json_passes_the_kind_on(self):
        r = self.me({**SERVICE_SELF, 'scopes': ['account:read']}, SERVICE_ME, '--json')
        out = json.loads(r.stdout)
        self.assertEqual('service', out['account']['kind'])
        self.assertIsNone(out['account']['email'])

    def test_person_as_before_with_and_without_kind(self):
        for kind in ({}, {'kind': 'human', 'displayName': 'me@example.com'}):  # {}: an older server
            token = {**TOKEN, **kind, 'userId': 42, 'email': 'me@example.com', 'scopes': ['account:read']}
            r = self.me(token, {**PERSON_ME, **kind})
            self.assertEqual(0, r.returncode, r.stderr)
            self.assertRegex(r.stdout, r'Email\s+me@example.com')
            self.assertRegex(r.stdout, r'Role\s+User')
            self.assertIn('aiTTS', r.stdout)
            self.assertNotIn('Service account', r.stdout)
            r = self.me({**token, 'scopes': []})
            self.assertRegex(r.stdout, r'Email\s+me@example.com')

    def test_disabled_service_account_says_so(self):
        self.server.answers = {'/api/v2/cli-tokens/self': (403, {'error': 'account_disabled',
                                                                 'message': 'This service account is disabled'})}
        r = self.run_me()
        self.assertNotEqual(0, r.returncode)
        self.assertIn('This service account is disabled', r.stderr + r.stdout)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary', required=True)
    args, rest = parser.parse_known_args()
    InfoTests.binary = str(Path(args.binary).resolve())
    unittest.main(argv=[__file__, *rest])
