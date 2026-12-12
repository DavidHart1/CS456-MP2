"""Local vulnerability demonstrations: passing tests confirm the reported behavior."""

import ast
import math
import random
import unittest
from datetime import datetime, timedelta
from http.cookies import SimpleCookie
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import authentication as auth
import banking_app as bank
import bcrypt
import requests


class SecurityReproductions(unittest.TestCase):
    USER = "review-user"
    OTHER_USER = "review-other"
    PASSWORD = "synthetic-review-password"

    @classmethod
    def setUpClass(cls):
        # Reduced work factor is only for disposable test credentials.
        password_hash = bcrypt.hashpw(cls.PASSWORD.encode(), bcrypt.gensalt(rounds=4))
        cls.credentials = f"{cls.USER},{password_hash.decode()}\n"
        cls.privileges = f"{cls.USER},standard\n{cls.OTHER_USER},standard\n"

    def setUp(self):
        self.addCleanup(patch.stopall)
        patch.object(auth, "active_session_tokens", []).start()
        patch.object(auth, "SESSION_TABLE", []).start()
        patch.object(auth, "lock_out_table", {}).start()
        patch.object(auth, "login_table", []).start()
        patch.object(
            bank,
            "accounts",
            {
                self.USER: bank.Account(self.USER, 5.0),
                self.OTHER_USER: bank.Account(self.OTHER_USER, 5.0),
            },
        ).start()
        self.enterContext(patch.dict(auth.app.config, TESTING=True))
        self.enterContext(patch.dict(bank.app.config, TESTING=True))
        patch.object(auth, "open", self.open_credentials, create=True).start()
        patch.object(bank, "open", self.open_privileges, create=True).start()
        self.auth_client = auth.app.test_client()
        self.client = bank.app.test_client()
        self.auth_calls = []
        patch.object(bank.requests, "post", self.auth_post).start()

    def open_credentials(self, filename, mode):
        self.assertEqual((filename, mode), ("creds.csv", "r"))
        return StringIO(self.credentials)

    def open_privileges(self, filename, mode):
        self.assertEqual((filename, mode), ("privileges.csv", "r"))
        return StringIO(self.privileges)

    def auth_post(self, url, *, json, timeout):
        self.assertEqual(timeout, 3)
        self.assertEqual(urlsplit(url).netloc, urlsplit(bank.AUTH_URL).netloc)
        path = urlsplit(url).path
        self.assertIn(path, ("/login", "/check_token", "/logout"))
        local_response = self.auth_client.post(path, json=json)
        self.auth_calls.append((path, local_response.status_code))
        response = requests.Response()
        response.status_code = local_response.status_code
        response._content = local_response.data
        response.encoding = "utf-8"
        return response

    def login(self):
        response = self.client.post(
            "/login",
            data={"username": self.USER, "password": self.PASSWORD},
            base_url="https://localhost",
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/dashboard"))
        cookie = SimpleCookie()
        cookie.load(response.headers["Set-Cookie"])
        self.assertIn("session_token", cookie)
        self.assertTrue(cookie["session_token"].value)
        return cookie["session_token"]

    def test_01_transaction_amounts(self):
        self.login()
        payloads = (
            ("negative withdrawal", "/withdraw", "-10", 15.0),
            ("negative deposit", "/deposit", "-10", -5.0),
            ("overflow deposit", "/deposit", "1e309", math.inf),
            ("overflow withdrawal", "/withdraw", "-1e309", math.inf),
            ("NaN deposit", "/deposit", "NaN", math.nan),
            ("NaN withdrawal", "/withdraw", "NaN", math.nan),
        )
        for label, endpoint, amount, expected in payloads:
            with self.subTest(payload=label):
                bank.accounts[self.USER] = bank.Account(self.USER, 5.0)
                response = self.client.post(
                    endpoint,
                    data=f'{{"name": "{self.USER}", "amount": {amount}}}',
                    content_type="application/json",
                    base_url="https://localhost",
                )
                self.assertEqual(response.status_code, 200)
                actual = bank.accounts[self.USER].get_balance()
                if math.isnan(expected):
                    self.assertTrue(math.isnan(actual))
                    self.assertTrue(math.isnan(response.get_json()["balance"]))
                else:
                    self.assertEqual(actual, expected)
                    self.assertEqual(response.get_json()["balance"], expected)
                self.assertEqual(bank.accounts[self.OTHER_USER].get_balance(), 5.0)
                print(f"TC-01 {label}: HTTP 200; balance 5.0 -> {actual}")

    def test_02_logout_replay(self):
        cookie = self.login()
        replay_client = bank.app.test_client()
        replay_client.set_cookie("session_token", cookie.value)
        payload = {"name": self.USER}
        before = replay_client.open(
            "/balance", method="QUERY", json=payload, base_url="https://localhost"
        )
        self.assertEqual(before.status_code, 200)
        response = self.client.get("/logout", base_url="https://localhost")
        self.assertEqual(response.status_code, 302)
        self.assertIn(("/logout", 404), self.auth_calls)
        deleted_cookie = SimpleCookie()
        deleted_cookie.load(response.headers["Set-Cookie"])
        self.assertEqual(deleted_cookie["session_token"].value, "")
        after = replay_client.open(
            "/balance", method="QUERY", json=payload, base_url="https://localhost"
        )
        self.assertEqual(after.status_code, 200)
        self.assertEqual(after.get_json(), {"balance": 5.0})
        print("TC-02 logout: auth HTTP 404; browser cookie cleared; replay HTTP 200")

    def test_03_noncryptographic_token_generator(self):
        with patch.object(auth, "random", random.Random(456)):
            state = auth.random.getstate()
            first = auth.generate_token()
            second = auth.generate_token()
            self.assertNotEqual(first, second)
            auth.random.setstate(state)
            self.assertEqual(first, auth.generate_token())
            self.assertEqual(second, auth.generate_token())
        print("TC-03 restored PRNG state reproduces two consecutive tokens (redacted)")

    def test_04_stale_authentication_state(self):
        class Clock(datetime):
            current = datetime(2030, 1, 1)

            @classmethod
            def now(cls):
                return cls.current

        with patch.object(auth, "datetime", Clock):
            for number in range(8):
                failed = self.auth_client.post(
                    "/login", json={"username": f"unknown-{number}", "password": "invalid"}
                )
                self.assertEqual(failed.status_code, 401)
                accepted = self.auth_client.post(
                    "/login", json={"username": self.USER, "password": self.PASSWORD}
                )
                self.assertEqual(accepted.status_code, 200)
            self.assertEqual(len(auth.login_table), 8)
            self.assertEqual(len(auth.SESSION_TABLE), 8)
            Clock.current += timedelta(minutes=6)
            self.assertTrue(
                all(session.expire_at < Clock.current for _, session in auth.SESSION_TABLE)
            )
            checked = self.auth_client.post(
                "/check_token", json={"session_token": "never-issued"}
            )
            self.assertEqual(checked.status_code, 401)
            failed = self.auth_client.post(
                "/login", json={"username": "unknown-final", "password": "invalid"}
            )
            self.assertEqual(failed.status_code, 401)
            self.assertEqual(len(auth.login_table), 9)
            self.assertEqual(len(auth.SESSION_TABLE), 8)
            self.assertEqual(len(auth.active_session_tokens), 8)
        print("TC-04 after 6 simulated minutes: 9 failed-attempt records; 8 expired sessions")

    def test_05_cookie_attributes(self):
        cookie = self.login()
        self.assertTrue(cookie["httponly"])
        self.assertFalse(cookie["secure"])
        self.assertFalse(cookie["samesite"])
        print("TC-05 HTTPS login: HttpOnly=True; Secure=False; SameSite=absent")

    def test_06_debug_entry_points(self):
        for module in (auth, bank):
            with self.subTest(module=module.__name__):
                source_path = Path(module.__file__)
                tree = ast.parse(source_path.read_text(encoding="utf-8"))
                debug_calls = [
                    node
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "app"
                    and node.func.attr == "run"
                    and any(
                        keyword.arg == "debug"
                        and isinstance(keyword.value, ast.Constant)
                        and keyword.value.value is True
                        for keyword in node.keywords
                    )
                ]
                self.assertEqual(len(debug_calls), 1)
                print(f"TC-06 {source_path.name}:{debug_calls[0].lineno}: app.run(debug=True)")

    def test_control_missing_authentication(self):
        for endpoint in ("/deposit", "/withdraw"):
            with self.subTest(endpoint=endpoint):
                response = self.client.post(endpoint, json={"name": self.USER, "amount": -10})
                self.assertEqual(response.status_code, 401)
                self.assertEqual(bank.accounts[self.USER].get_balance(), 5.0)
        print("CONTROL unauthenticated transactions: HTTP 401; balance unchanged")

    def test_control_cross_account_authorization(self):
        self.login()
        for endpoint, method in (("/balance", "QUERY"), ("/deposit", "POST"), ("/withdraw", "POST")):
            with self.subTest(endpoint=endpoint):
                response = self.client.open(
                    endpoint,
                    method=method,
                    json={"name": self.OTHER_USER, "amount": -10},
                    base_url="https://localhost",
                )
                self.assertEqual(response.status_code, 401)
                self.assertEqual(bank.accounts[self.OTHER_USER].get_balance(), 5.0)
                self.assertEqual(bank.accounts[self.USER].get_balance(), 5.0)
        print("CONTROL cross-account requests: HTTP 401; both balances unchanged")

    def test_control_expired_token(self):
        cookie = self.login()
        session = next(
            session for token, session in auth.SESSION_TABLE if token == cookie.value
        )
        session.expire_at = datetime.now() - timedelta(seconds=1)
        response = self.client.open(
            "/balance",
            method="QUERY",
            json={"name": self.USER},
            base_url="https://localhost",
        )
        self.assertEqual(response.status_code, 401)
        self.assertNotIn(cookie.value, auth.active_session_tokens)
        self.assertFalse(any(token == cookie.value for token, _ in auth.SESSION_TABLE))
        print("CONTROL expired token: HTTP 401; presented token removed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
