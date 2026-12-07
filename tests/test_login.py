#!/usr/bin/env python3
"""Login tests for gn-cli against a local mock of the nextgen auth endpoints.

    python3 tests/test_login.py --binary build/gn-cli -v

Covers accounts with an authenticator app (/api/v2/auth/login answers totp_required, then
/api/v2/auth/login/totp), scripted (--totp-code) and typed at a prompt (a pseudo-terminal),
plus the plain password login staying as it was. Nothing leaves 127.0.0.1.
"""
import argparse
import json
import os
import select
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

GOOD_CODE = '123456'
RECOVERY = 'abcde-fghjk'  # the server ignores dashes and case
CHALLENGE = 'challenge-token-1'


class State:
    def __init__(self):
        self.totp = True
        self.terminated = False  # login answers account_terminated, /me a 403
        self.locked = False
        self.attempts = 0
        self.recovery_used = False
        self.requests = []  # (path, form)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, status=200):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def ok(self):
        return {'error': 'ok', 'message': 'ok', 'token': 'session-token', 'userId': 42,
                'roleAccessLevel': 1, 'masterToken': 'master-token'}

    def do_POST(self):
        st = self.server.state
        length = int(self.headers.get('Content-Length') or 0)
        form = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(length).decode()).items()}
        st.requests.append((self.path, form))
        if self.path == '/api/v2/auth/login':
            if form.get('password') != 'hunter2':
                return self.reply({'error': 'wrong_password'})
            if st.terminated:
                return self.reply({'error': 'account_terminated', 'message': 'Account terminated'})
            if st.totp:
                return self.reply({'error': 'totp_required', 'token': CHALLENGE, 'userId': 42,
                                   'message': 'Enter the code from your authenticator app.'})
            return self.reply(self.ok())
        if self.path == '/api/v2/auth/login/totp':
            if form.get('totpToken') != CHALLENGE:
                return self.reply({'error': 'invalid_challenge'})
            if st.terminated:  # AccountTerminatedAdvice: the code step can't issue a session
                return self.reply({'error': 'account_terminated', 'message': 'Account terminated'}, 403)
            if st.locked:
                return self.reply({'error': 'totp_locked',
                                   'message': 'Too many wrong codes. Try again after 2026-12-03T10:15:00Z.'})
            st.attempts += 1
            code = form.get('code', '').replace(' ', '').replace('-', '').lower()
            if code == GOOD_CODE:
                return self.reply(self.ok())
            if code == RECOVERY.replace('-', '') and not st.recovery_used:
                st.recovery_used = True
                return self.reply(self.ok())
            if st.attempts >= 5:
                return self.reply({'error': 'too_many_attempts'})
            return self.reply({'error': 'wrong_code', 'message': 'That code is wrong.'})
        self.send_response(404)
        self.end_headers()

    def do_GET(self):
        st = self.server.state
        st.requests.append((self.path, {}))
        if self.path.startswith('/api/v2/auth/me'):
            if st.terminated:  # TokenAuthenticationFilter's answer
                return self.reply({'error': 'account_terminated', 'message': 'Account terminated'}, 403)
            return self.reply({'id': 42, 'email': 'me@example.com', 'rolePermissionLevel': 1})
        self.send_response(404)
        self.end_headers()


class LoginTests(unittest.TestCase):
    binary = ''

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.state = State()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.state = self.state
        self.base = 'http://127.0.0.1:' + str(self.server.server_port)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def env(self, interactive=False):
        env = dict(os.environ, GN_CLI_CONFIG_DIR=str(self.root / 'config'), GN_ACCEPT_TERMS='1')
        for k in ('CI', 'GN_NONINTERACTIVE', 'DEBIAN_FRONTEND', 'GN_TOKEN'):
            env.pop(k, None)
        if not interactive:
            env['CI'] = 'true'
        return env

    def login(self, *extra, password='hunter2', success=True):
        args = [self.binary, '--no-unicode', '--no-color', '--noninteractive', '--api-url', self.base,
                'auth', 'login', '-e', 'me@example.com', '--password-stdin', *extra]
        r = subprocess.run(args, input=password + '\n', env=self.env(), cwd=self.root,
                           capture_output=True, text=True, timeout=30)
        if success:
            self.assertEqual(0, r.returncode, r.stderr + r.stdout)
        else:
            self.assertNotEqual(0, r.returncode, r.stdout)
        return r

    def creds(self):
        p = self.root / 'config' / 'credentials.json'
        return json.loads(p.read_text()) if p.exists() else None

    def totp_calls(self):
        return [f for p, f in self.state.requests if p == '/api/v2/auth/login/totp']

    # --- scripted

    def test_totp_code_option_logs_in(self):
        self.login('--totp-code', ' 123 456 ')
        calls = self.totp_calls()
        self.assertEqual(1, len(calls))
        self.assertEqual(CHALLENGE, calls[0]['totpToken'])
        self.assertEqual('123 456', calls[0]['code'])  # trimmed; inner spaces are the server's business
        c = self.creds()
        self.assertEqual('session-token', c['token'])
        self.assertEqual('master-token', c['masterToken'])

    def test_recovery_code_works_in_the_same_option(self):
        self.login('--totp-code', RECOVERY)
        self.assertTrue(self.state.recovery_used)
        self.assertIsNotNone(self.creds())

    def test_wrong_code_fails_without_saving(self):
        r = self.login('--totp-code', '000000', success=False)
        self.assertIn('code is wrong', r.stderr + r.stdout)
        self.assertEqual(1, len(self.totp_calls()))  # scripted: no retries
        self.assertIsNone(self.creds())

    def test_without_code_noninteractive_explains(self):
        r = self.login(success=False)
        self.assertIn('--totp-code', r.stderr + r.stdout)
        self.assertEqual([], self.totp_calls())
        self.assertIsNone(self.creds())

    def test_lockout_shows_the_servers_time(self):
        self.state.locked = True
        r = self.login('--totp-code', GOOD_CODE, success=False)
        self.assertIn('2026-12-03T10:15:00Z', r.stderr + r.stdout)

    def test_account_without_totp_unchanged(self):
        self.state.totp = False
        self.login('--totp-code', GOOD_CODE)  # ignored: never asked for
        self.assertEqual([], self.totp_calls())
        self.assertEqual('session-token', self.creds()['token'])

    # --- terminated accounts

    def test_terminated_account_login_says_so(self):
        self.state.terminated = True
        self.state.totp = False
        r = self.login(success=False)
        self.assertIn('Account terminated', r.stderr + r.stdout)
        self.assertIsNone(self.creds())

    def test_terminated_during_the_code_step_says_so(self):
        self.login('--totp-code', GOOD_CODE)  # a saved session for the account
        self.state.terminated = False
        st = self.state
        # Terminated between the password and the code: the code step answers 403.
        orig = Handler.do_POST

        def terminate_after_password(handler):
            orig(handler)
            if handler.path == '/api/v2/auth/login':
                st.terminated = True
        Handler.do_POST = terminate_after_password
        try:
            r = self.login('--totp-code', GOOD_CODE, success=False)
        finally:
            Handler.do_POST = orig
        self.assertIn('Account terminated', r.stderr + r.stdout)
        self.assertNotIn('The server said no', r.stderr + r.stdout)
        self.assertIsNone(self.creds())  # the saved session of that account is gone

    def test_saved_session_of_a_terminated_account_is_removed(self):
        self.login('--totp-code', GOOD_CODE)
        self.assertIsNotNone(self.creds())
        self.state.terminated = True
        r = subprocess.run([self.binary, '--no-unicode', '--no-color', '--noninteractive', '--api-url', self.base, 'me'],
                           env=self.env(), cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(0, r.returncode, r.stdout)
        self.assertIn('Account terminated', r.stderr + r.stdout)
        self.assertIsNone(self.creds())

    # --- typed at a prompt

    def run_pty(self, answers):
        """Run auth login on a pseudo-terminal; answers are typed one per prompt."""
        import pty  # POSIX only
        master, slave = pty.openpty()
        p = subprocess.Popen([self.binary, '--no-unicode', '--no-color', '--api-url', self.base,
                              'auth', 'login', '-e', 'me@example.com'],
                             stdin=slave, stdout=slave, stderr=slave, env=self.env(interactive=True),
                             cwd=self.root, close_fds=True)
        os.close(slave)
        out = b''
        pending = list(answers)
        deadline = time.time() + 20
        prompts_seen = 0
        while time.time() < deadline:
            r, _, _ = select.select([master], [], [], 0.2)
            if r:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                out += chunk
            # Answer each new prompt ("Password:" or "Code:") once.
            prompts = out.count(b'Password:') + out.count(b'Code:')
            if prompts > prompts_seen and pending:
                prompts_seen = prompts
                os.write(master, (pending.pop(0) + '\n').encode())
            if p.poll() is not None and not r:
                break
        p.wait(timeout=10)
        os.close(master)
        return p.returncode, out.decode(errors='replace')

    @unittest.skipIf(os.name == 'nt', 'needs a POSIX pseudo-terminal')
    def test_prompt_retries_a_wrong_code(self):
        rc, out = self.run_pty(['hunter2', '111111', GOOD_CODE])
        self.assertEqual(0, rc, out)
        self.assertIn('authenticator app', out)
        self.assertIn('code is wrong', out)
        self.assertEqual(2, len(self.totp_calls()))
        self.assertIsNotNone(self.creds())

    @unittest.skipIf(os.name == 'nt', 'needs a POSIX pseudo-terminal')
    def test_prompt_stops_when_the_server_gives_up(self):
        rc, out = self.run_pty(['hunter2'] + ['000000'] * 6)
        self.assertNotEqual(0, rc, out)
        self.assertEqual(5, len(self.totp_calls()))  # never more than the challenge allows
        self.assertIn('Log in again', out)
        self.assertIsNone(self.creds())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary', required=True)
    args, rest = parser.parse_known_args()
    LoginTests.binary = str(Path(args.binary).resolve())
    unittest.main(argv=[__file__, *rest])
