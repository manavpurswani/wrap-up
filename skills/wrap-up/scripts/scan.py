#!/usr/bin/env python3
"""Scan wrap-up drafts for secrets and personal details before they reach git.

Usage:  scan.py FILE [FILE ...]      (use "-" to read stdin)

Prints one line per finding as  FILE:LINE: [category] masked-snippet
and exits 1 if anything was found, 0 if clean. Snippets are masked on purpose,
so the scan output never re-leaks what it found.

Categories:
  secret           high-confidence credential format (keys, tokens, private keys)
  possible-secret  something assigned to a name like password/token/api_key
  email            an email address (noreply and example addresses are ignored)
  phone            a phone number: separated North American style, or international with a +
  card             a payment card number (passes the Luhn check; well-known test cards are ignored)
  id-number        a US Social Security number
  home-path        an absolute home directory that exposes an OS username

This is a pattern matcher, not a reader. A clean result does not prove an entry
is safe: names, employers, clients and internal URLs still need a human read.
"""
import re
import sys

SECRET = [
    ("private-key", r"-----BEGIN [A-Z ]*PRIVATE KEY[A-Z ]*-----"),
    ("age-key", r"\bAGE-SECRET-KEY-1[0-9A-Z]{58}\b"),
    ("aws-key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("github-token", r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    ("github-pat", r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    ("api-key", r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    ("slack-token", r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    ("google-key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("stripe-key", r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}\b"),
    ("resend-key", r"\bre_[A-Za-z0-9]{8,}_[A-Za-z0-9]{16,}\b"),
    ("sendgrid-key", r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),
    ("npm-token", r"\bnpm_[A-Za-z0-9]{36}\b"),
    ("huggingface-token", r"\bhf_[A-Za-z0-9]{30,}\b"),
    ("supabase-token", r"\bsbp_[a-f0-9]{40}\b"),
    ("gitlab-token", r"\bgl(?:pat|dt|rt|ptt|cbt|soat)-[A-Za-z0-9_-]{20,}"),
    ("slack-webhook", r"hooks\.slack\.com/(?:services|workflows|triggers)/[A-Za-z0-9/_-]{20,}"),
    ("discord-webhook", r"discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]{20,}"),
    ("stripe-webhook-secret", r"\bwhsec_[A-Za-z0-9]{24,}\b"),
    ("shopify-token", r"\bshp(?:at|ca|pa|ss)_[a-fA-F0-9]{32}\b"),
    ("linear-key", r"\blin_api_[A-Za-z0-9]{32,}\b"),
    ("telegram-bot-token", r"\b\d{8,10}:AA[A-Za-z0-9_-]{33}\b"),
    ("doppler-token", r"\bdp\.(?:st|ct|sa|scim|audit|pt)\.[A-Za-z0-9._-]{40,}"),
    ("azure-storage-key", r"AccountKey=[A-Za-z0-9+/]{40,}={0,2}"),
    ("jwt", r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("url-credentials", r"://[^/\s:@]+:[^/\s@]+@"),
]

GENERIC = re.compile(
    r"""(?ix)
    (?:
      # DB_PASSWORD=..., "client_secret": "...", aws_secret_access_key = ...
      \b\w*?(?:api[_-]?key|secret|token|passwd|password|pwd|auth\w*)\w*
      ['"]?\s*[:=]\s*['"]?
    |
      \bbearer\s+
    )
    (?P<value>[A-Za-z0-9/+_\-.~]{12,})""",
)
# Values that are references to a secret, not the secret itself.
REFERENCE = re.compile(r"(?i)process\.env|os\.environ|getenv|\$\{|<[^>]+>|your[_-]|example|placeholder|xxxx")

# The lookbehind starts a match only where a run of address characters starts,
# so a long line without an @ is read once, not once per character.
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
EMAIL_IGNORE = re.compile(r"(?i)^(?:git|noreply|no-reply)@|@(?:example\.(?:com|org|net)|users\.noreply\.github\.com)$|\.noreply\.")

PHONE = re.compile(r"(?<![\w.])(?:\+\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\w])")
# +44 20 7946 0958, +91 98765 43210, +4915112345678: 8 to 15 digits after the +.
PHONE_INTL = re.compile(r"(?<![\w+])\+\d(?:[\s.-]?\(?\d\)?){7,14}(?![\w])")

CARD = re.compile(r"(?<![\w.-])\d(?:[ -]?\d){12,18}(?![\w-]|\.\d)")
# Visa, Mastercard, Amex, Diners, Discover, JCB, UnionPay. Keeps out epoch-millisecond
# timestamps and 17-19 digit IDs, which start with 1.
CARD_PREFIX = re.compile(r"4|5[1-5]|2[2-7]|3[0478]|6")
TEST_CARDS = {"4242424242424242", "4000056655665556", "5555555555554444", "2223003122003222",
              "5200828282828210", "5105105105105100", "378282246310005", "371449635398431",
              "6011111111111117", "3056930009020004", "36227206271667", "3566002020360505",
              "6200000000000005", "4111111111111111", "4012888888881881", "4000000000000002",
              "4000000000009995", "4000002500003155", "4000000000000077"}
SSN = re.compile(r"(?<![\w-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\w-])")

HOME = re.compile(r"(?:/Users/|/home/|[A-Za-z]:[\\/](?i:users)[\\/])(?P<name>[^/\\\s'\"`)]+)")
HOME_GENERIC = {"user", "username", "you", "name", "me", "example", "shared", "runner", "<user>", "$user", "public", "default", "all users"}


def mask(text):
    text = text.strip()
    if len(text) <= 6:
        return "*" * len(text)
    return f"{text[:3]}…({len(text)} chars)"


def luhn(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return len(set(digits)) > 1 and total % 10 == 0


def scan_line(line):
    hits = []
    credential_spans = []
    for label, pattern in SECRET:
        for m in re.finditer(pattern, line):
            hits.append(("secret", f"{label} {mask(m.group(0))}"))
            credential_spans.append(m.span())
    for m in GENERIC.finditer(line):
        value = m.group("value")
        # Skip a value already reported as a known credential format, not the whole line.
        inside_credential = any(s <= m.start("value") < e or m.start("value") <= s < m.end("value")
                                for s, e in credential_spans)
        if not REFERENCE.search(value) and not inside_credential:
            hits.append(("possible-secret", mask(value)))
    for m in EMAIL.finditer(line):
        # user:pass@host inside a credentialed URL is already reported once.
        inside_credential = any(s <= m.start() < e for s, e in credential_spans)
        if not EMAIL_IGNORE.search(m.group(0)) and not inside_credential:
            hits.append(("email", mask(m.group(0))))
    phone_spans = []
    for m in PHONE.finditer(line):
        hits.append(("phone", mask(m.group(0))))
        phone_spans.append(m.span())
    for m in PHONE_INTL.finditer(line):
        if not any(s <= m.start() < e for s, e in phone_spans):
            hits.append(("phone", mask(m.group(0))))
            phone_spans.append(m.span())
    for m in CARD.finditer(line):
        digits = re.sub(r"\D", "", m.group(0))
        if CARD_PREFIX.match(digits) and luhn(digits) and digits not in TEST_CARDS and not any(s <= m.start() < e for s, e in phone_spans):
            hits.append(("card", mask(m.group(0))))
    for m in SSN.finditer(line):
        hits.append(("id-number", mask(m.group(0))))
    for m in HOME.finditer(line):
        if m.group("name").lower() not in HOME_GENERIC:
            hits.append(("home-path", mask(m.group(0))))
    return hits


def scan(name, text):
    found = 0
    for number, line in enumerate(text.splitlines(), 1):
        for category, snippet in scan_line(line):
            print(f"{name}:{number}: [{category}] {snippet}")
            found += 1
    return found


def main(argv):
    if not argv:
        print("\n\n".join(__doc__.strip().split("\n\n")[:2]), file=sys.stderr)
        return 2
    total = 0
    for path in argv:
        if path == "-":
            total += scan("<stdin>", sys.stdin.read())
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                total += scan(path, handle.read())
        except OSError as err:
            print(f"{path}: cannot read ({err.strerror})", file=sys.stderr)
            return 2
    if total:
        print(f"{total} finding(s)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
