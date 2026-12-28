# Changelog

## [0.2.4] - 2026-12-28

- `ADMINS`: only these senders may send `/connect`, `/model`, `/models` or a model alias. Other allowed senders get a short refusal (Russian and English), and the prompt has a line "Sender role: admin" or "Sender role: user". Empty = the old behaviour.
- `SPF_DOMAINS` + `SPF_RECEIVER`: opt-in SPF path for a sender domain without DKIM. The bridge reads only the `Received-SPF` that the receiving server wrote above its own top `Received` header, and the envelope-from domain must be the From domain.
- Attachments of a report may come from `HOME`, `/tmp`, `WORKSPACE` (new) and `ATTACH_DIRS`. The bridge checks the path of the file that it really opened (`/proc/self/fd`), so a symlink that the agent swaps in after the first check cannot point outside.
- `check` prints `ADMINS` and fails when `ADMINS` is set but has no address.
- Review fixes (Cursor Bugbot on PR #2):
  - A task that waits in the queue (after "Accepted", before a worker is free) is kept in the state file and starts again after a restart. Before, a restart lost it.
  - `ADMINS` fails closed: a value with no address (a typo, a `!command` that prints nothing) makes nobody an admin, not everybody.
  - An injected turn (`pi-my-last-email inject`, also when the agent scheduled it) names the senders of the thread and carries the lowest role among them. It no longer says "Message from the owner".
  - After a restart, the turns of one thread run in one worker in order: the stopped turn first, then the queued mail by arrival time.
  - The model alias of a mail stays with its task. A later alias in the same thread does not change a task that already waits.
  - The agent env keeps `PMLE_CONFIG_DIR`, `PMLE_DATA_DIR` and `PMLE_STATE_DIR`, so `inject` from the agent finds a service with a custom state folder.
- Attachments nested in multipart/alternative (Apple Mail forwards) are saved for the agent.
- Known, not fixed: commands (`/connect claude`) and send retries run in the poll loop and can delay intake for minutes; an injected report goes to the last sender of the thread.
- Tests: units 42 checks (SPF, ADMINS, attachment, inject role, queue restart order), e2e 41 checks.

## [0.2.3] - 2026-12-17

- The trust check, commands and the "Accepted" reply run when the mail arrives. Only the Pi turn waits for a free worker. When all workers are busy, the "Accepted" reply says so and gives the number of tasks that wait before this one.
- The agent shell gets `MAIL_SESSION` (the session of the thread). The default prompt tells the agent to start long jobs in the background and schedule a check with `pi-my-last-email inject "$MAIL_SESSION" ...`, not to wait in the turn.

## [0.2.2] - 2026-12-14

- The default signature is "-- " + "Sent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>". The "Accepted" reply carries it too (other auto mail does not). `SIGNATURE` in config.env still replaces it; empty = no signature.
- New header image with the new signature.
- Publish workflow: an optional `NPM_TOKEN` repo secret for the first npm publish; later releases use trusted publishing.

## [0.2.1] - 2026-12-13 (not published to npm)

- The default signature has a link to the repo: "-- / Sent from my Pi / https://github.com/getbeton/pi-my-last-email".

## [0.2.0] - 2026-12-10

- Name: pi-my-last-email (was sent-from-my-pi). CLI `pi-my-last-email`, env prefix `PMLE_`, folders `~/.config/pi-my-last-email` and so on. Replies still end with "Sent from my Pi".
- `/connect [provider] [key]` by mail for every provider of `pi auth login`: device codes, sign-in links with a code reply, API keys, and `/connect claude` (Claude Code + pi-claude-agent-sdk). Mails with a key or a code are deleted from the IMAP mailbox. `/models`, `/model provider/id`.
- SendGrid as the sender (`MAIL_OUT=sendgrid`), `FROM_ADDRESS` with Reply-To to the agent address.
- `MAIL_IN=postgres` and `contrib/sendgrid-inbound-parse` (SendGrid Inbound Parse -> webhook -> table).
- `!command` config values (keys stay in a vault), `PEOPLE`, `NOTIFY_EACH`, `SESSIONS_DIR`, `INBOX_DIR`; the fallback goes back to `MODEL` when a thread already runs on `FALLBACK_MODEL`.
- Setup: "e) later, by mail" is the default model step; SendGrid questions.
- README in the getbeton format (header, Ask AI row, badges), SECURITY.md, license holder PGS Scheben, Inc.
- Review fixes (a Pi review and Cursor Bugbot): one copy of each key header, agent address only from a signed To/Cc, Date and Message-ID must be signed, no `l=`; replay keys only for mail that passed, kept by age (no count limit); Gmail key mails deleted from Trash too; logins under a lock; forwarded text stays in a reply; send retries and kept reports; `SYNC_REPOS` comma-separated; export lists symlinks and stops on a target outside home.
- New header image (assets/header.html -> header.png, social.png).
- Tests: e2e 40 checks (with real `pi auth login` flows), units 21 checks (SendGrid, Resend, Postgres).

## [0.1.0] - 2026-12-10

First private preview.

- Bridge: IMAP or Resend inbound, SMTP or Resend outbound; DKIM trust check (optional selector pinning, To/Cc cover switch for Microsoft 365 senders); thread -> Pi session; "Accepted" auto-reply; model per thread by `/alias`; fallback model on a usage limit; resume after restart; attachments in and out; agent-started mail; local inject; auto-reply and self-mail guards; notices by mail or Telegram.
- Installer: one command as root (user `agent`, Node.js 24, swap on small hosts, linger) or as a user; Pi from npm; venv without python3-venv when needed.
- CLI: setup wizard (interactive or `PMLE_*`), login, check, service commands, send, inject, git sync with gitleaks, export from your machine over SSH, import, update.
- Pi package skill `pi-my-last-email`.
- `tests/e2e.py`: local IMAP + SMTP + DKIM, 21 checks.
