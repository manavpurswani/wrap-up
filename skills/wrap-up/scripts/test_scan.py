#!/usr/bin/env python3
"""Regression tests for scan.py. Run:  python3 -I scripts/test_scan.py

Fake credentials are assembled at runtime so this file never contains a
literal token that a secret scanner would flag.
"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scan  # noqa: E402


def categories(line):
    return [category for category, _ in scan.scan_line(line)]


class Detects(unittest.TestCase):
    def test_aws_key(self):
        self.assertEqual(categories("key AKIA" + "A" * 16), ["secret"])

    def test_github_token(self):
        self.assertEqual(categories("t ghp_" + "a1B2" * 10), ["secret"])

    def test_api_key(self):
        self.assertEqual(categories("sk-" + "x9Y8" * 8), ["secret"])

    def test_private_key_header(self):
        self.assertEqual(categories("-----BEGIN RSA PRIVATE KEY-----"), ["secret"])

    def test_jwt(self):
        self.assertEqual(categories("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijk123"), ["secret"])

    def test_more_key_formats(self):
        for key in ("re_" + "a1B2c3D4" + "_" + "x" * 24, "SG." + "a" * 22 + "." + "b" * 43,
                    "npm_" + "c" * 36, "hf_" + "d" * 34, "sbp_" + "e" * 40):
            self.assertEqual(categories(f"using {key} here"), ["secret"], key)

    def test_long_lines_stay_fast(self):
        import time
        for line in ("a." * 40000 + "!", "a@" + "aa." * 30000 + "!", "x@" * 40000, "4-" * 40000, "+1" * 40000,
                     "a_" * 40000 + "=x"):
            start = time.time()
            scan.scan_line(line)
            self.assertLess(time.time() - start, 2, line[:10])

    def test_credentialed_url_reported_once(self):
        # Previously also reported the user:pass@host as an email.
        self.assertEqual(categories("postgres://admin:" + "pw" * 5 + "@db.internal:5432/app"), ["secret"])

    def test_generic_assignment(self):
        self.assertEqual(categories("API_KEY=" + "q7Zk" * 5), ["possible-secret"])

    def test_email(self):
        self.assertEqual(categories("mail jane.doe@gmail.com"), ["email"])

    def test_phone(self):
        self.assertEqual(categories("call 415-555-0134"), ["phone"])

    def test_home_path(self):
        self.assertEqual(categories("see /Users/someone/Desktop/x.ts"), ["home-path"])
        self.assertEqual(categories(r"see C:\Users\someone\x.ts"), ["home-path"])


class DetectsMore(unittest.TestCase):
    """Found missing when testing against leaked-secret fixtures in throwaway repos (1.4.0)."""

    def test_more_token_formats(self):
        for key in ("glpat-" + "Fake0" * 4,
                    "https://hooks.slack.com/services/T0000/B0000/" + "fake" * 6,
                    "https://discord.com/api/webhooks/1234567890/" + "fake-" * 6,
                    "whsec_" + "Fake0" * 6, "shpat_" + "0f" * 16, "lin_api_" + "Fake0" * 7,
                    "123456789:AA" + "F" * 33, "AGE-SECRET-KEY-1" + "Q" * 58, "dp.st.dev." + "Fake0" * 8,
                    "AccountKey=" + "FakeKey0" * 6 + "==", "-----BEGIN PGP PRIVATE KEY BLOCK-----"):
            self.assertEqual(categories(f"using {key} here"), ["secret"], key)

    def test_secret_names_with_a_prefix_or_quotes(self):
        value = "fake" + "Fake" * 3 + "123"
        for line in (f"export DATABASE_PASSWORD={value}", f'"password": "{value}"', f"client_secret: {value}",
                     f"aws_secret_access_key = {value}", f"Authorization: Bearer {value}"):
            self.assertEqual(categories(line), ["possible-secret"], line)

    def test_international_phone(self):
        for line in ("call +44 20 7946 0958", "call +91 98765 43210", "call +4915112345678"):
            self.assertEqual(categories(line), ["phone"], line)

    def test_two_secrets_on_one_line_are_both_reported(self):
        line = "deploy used glpat-" + "Fake0" * 4 + " and DB_PASSWORD=" + "fakeFake" * 2 + "1"
        self.assertEqual(sorted(categories(line)), ["possible-secret", "secret"])
        self.assertEqual(categories("token = ghp_" + "a1B2" * 10), ["secret"])

    def test_card_at_the_end_of_a_sentence(self):
        self.assertEqual(categories("the card was " + "4532 0151 1283 0366" + "."), ["card"])

    def test_card_and_ssn(self):
        self.assertEqual(categories("card " + " ".join(["4532", "0151", "1283", "0366"])), ["card"])
        self.assertEqual(categories("SSN " + "078-05-" + "1120"), ["id-number"])

    def test_windows_home_any_case_or_slash(self):
        self.assertEqual(categories(r"path c:\users\someone\x"), ["home-path"])
        self.assertEqual(categories("path C:/Users/someone/x"), ["home-path"])


class IgnoresSafeThings(unittest.TestCase):
    def test_clean_lines(self):
        for line in [
            "token: string",
            "password = process.env.DB_PASSWORD_VALUE",
            "git remote git@github.com:acme/repo.git",
            "Co-Authored-By: Claude <noreply@anthropic.com>",
            "contact test@example.com",
            "see /Users/<user>/x and ~/.claude/skills",
            "installed @types/node and react@18.3.1",
            "version 1.2.3, port 8080, commit e479b6e",
            "api_key lookup happens in src/auth/getKey.ts",
            "tested checkout with 4242 4242 4242 4242",
            "ts 1735219200000, id 123456789012345678, date 2026-12-26",
            "+1 more test, +12 lines, diff +120 -45, 1,234,567 rows",
            "Authorization: Bearer $GITHUB_TOKEN", "Bearer YOUR_ACCESS_TOKEN_HERE", "Bearer <token>",
            "uuid 123e4567-e89b-12d3-a456-426614174000, isbn 978-3-16-148410-0",
            r"C:\Users\Public\Desktop",
        ]:
            with self.subTest(line=line):
                self.assertEqual(categories(line), [])


class Output(unittest.TestCase):
    def test_snippets_are_masked(self):
        secret = "ghp_" + "a1B2" * 10
        buf = io.StringIO()
        with redirect_stdout(buf):
            scan.scan("f.md", f"token {secret}\n")
        self.assertNotIn(secret, buf.getvalue())
        self.assertNotIn(secret[:10], buf.getvalue())

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean = os.path.join(tmp, "clean.md")
            dirty = os.path.join(tmp, "dirty.md")
            with open(clean, "w") as f:
                f.write("nothing to see\r\nCRLF line\r\n")
            with open(dirty, "w") as f:
                f.write("mail jane.doe@gmail.com\n")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(scan.main([clean]), 0)
                self.assertEqual(scan.main([dirty]), 1)
                self.assertEqual(scan.main([os.path.join(tmp, "missing.md")]), 2)


if __name__ == "__main__":
    unittest.main()
