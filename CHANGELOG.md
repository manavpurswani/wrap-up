# Changelog

## 1.4.1 (2026-12-27)

- Adds the portable Agent Plugins manifest (`plugin.json` at the root), which
  OpenAI now recommends. Codex 0.146 and newer read it; older versions keep
  using `.codex-plugin/plugin.json`.
- In Claude Code the plugin answers to `/wrap-up` as well as
  `/keepsession:wrap-up`; the README says so.
- `verify.py` says plainly when the folder it's given doesn't exist or isn't a
  git repository, and `scan.py` prints its usage when run without files.

## 1.4.0 (2026-12-26)

Scanner fixes found by running wrap-up against throwaway repos seeded with
fake leaked keys and personal details.

- Catches more secrets: GitLab tokens, Slack and Discord webhook URLs, Stripe
  webhook secrets, Shopify, Linear, Telegram bot and Doppler tokens, Azure
  storage keys, age keys and PGP private keys.
- Catches passwords and tokens in more config shapes: `DB_PASSWORD=...`,
  `"password": "..."`, `client_secret: ...`, `Authorization: Bearer ...`.
  Before, a prefix like `DB_` or a quoted name hid them.
- Two secrets on one line are both reported. Before, a known key format on a
  line hid a password next to it.
- New checks for international phone numbers (`+44 20 ...`), payment card
  numbers (Luhn-checked; Stripe and other well-known test cards are ignored)
  and US Social Security numbers.
- Windows home paths are caught in any case and with forward slashes
  (`c:\users\...`, `C:/Users/...`).
- The dev-log README and handoff template copied into your repo read more
  plainly. Existing copies in your repos are left alone.
- Tests run in CI on Linux, macOS and Windows.

## 1.3.1 (2026-12-16)

- The secret scanner catches Resend, SendGrid, npm, Hugging Face and Supabase
  keys on their own, not only when written as NAME=value.
- The email check no longer slows down on very long lines.

## 1.3.0 (2026-12-16)

- Works in Codex as well as Claude Code.
- The repository is now manavpurswani/wrap-up. Old links redirect.

## 1.2.0 (2026-11-13)

- The plugin is now called keepsession. As a plugin the command is
  `/keepsession:wrap-up`.

## 1.1.1 (2026-11-13)

- Standing rules come only from what you tell it; it no longer reads Claude's
  memory or CLAUDE.md. No automatic network call.

## 1.1.0 (2026-11-13)

- Secret and personal-detail scan before saving, a verifier for the saved
  files, an offer to commit only the wrap-up files (never a push), one entry
  per repo touched.

## 1.0.0 (2026-11-12)

- First release.
