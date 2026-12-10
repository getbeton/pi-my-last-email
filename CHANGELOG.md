# Changelog

## [0.1.0] - 2026-12-10

First private preview.

- Bridge: IMAP or Resend inbound, SMTP or Resend outbound; DKIM trust check (optional selector pinning, To/Cc cover switch for Microsoft 365 senders); thread -> Pi session; "Accepted" auto-reply; model per thread by `/alias`; fallback model on a usage limit; resume after restart; attachments in and out; agent-started mail; local inject; auto-reply and self-mail guards; notices by mail or Telegram.
- Installer: one command as root (user `agent`, Node.js 24, swap on small hosts, linger) or as a user; Pi from npm; venv without python3-venv when needed.
- CLI: setup wizard (interactive or `PMLE_*`), login, check, service commands, send, inject, git sync with gitleaks, export from your machine over SSH, import, update.
- Pi package skill `pi-my-last-email`.
- `tests/e2e.py`: local IMAP + SMTP + DKIM, 21 checks.
