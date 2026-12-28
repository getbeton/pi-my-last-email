# Instructions for an AI agent that installs pi-my-last-email

Your human asked you to put an email agent on a Linux server. Follow these steps in order. Each step has a check. Stop and ask the human only where this file says "ask".

## What you need from the human (ask once, all together)

1. SSH access to the server: `user@host`. The login must have sudo, or you install without root (step 2).
2. The agent mailbox: the address and an app password (or a Resend API key). It must be a mailbox that only the agent reads. Do not use the human's own mailbox.
3. The addresses that may give tasks (`ALLOWED_SENDERS`). Ask if any of them is on Microsoft 365 / Outlook (then `DKIM_REQUIRE_TO=0`).
4. The model: which subscription or API key. The simplest path: after the setup, the human mails `/connect` to the agent and follows the link in the reply. You do not need to see any key.
5. What to move from the human's machine: which key files (`--secret`), which env file for tools (`--agent-env`), which git repos (`--repo`, `--sync-repo`).

Do not search the human's disk for keys. Take only the paths that the human names.

## 1. Install (on the server)

```bash
ssh user@host 'curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/install.sh | sudo PMLE_NO_SETUP=1 bash'
```

Check: the output ends with `Installed: <commit>` and `Next: pi-my-last-email setup`.

Private repo: clone it on the server with the human's git access, then `sudo bash install.sh --no-setup --repo <clone URL>` from the clone.

## 2. Without root

```bash
ssh user@host 'curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/install.sh | PMLE_NO_SETUP=1 bash'
```

The agent then runs as `user`. Systemd user services need linger: ask the human to run `sudo loginctl enable-linger user` once, or use `pi-my-last-email run` with nohup.

## 3. Setup without a terminal

Run as the agent user (`sudo -iu agent`). Pass secrets through the environment of one command, not through a file in a repo:

```bash
sudo -iu agent env PMLE_NONINTERACTIVE=1 \
  PMLE_AGENT_ADDRESS=pi@example.com PMLE_AGENT_NAME="Pi" PMLE_MAIL_PROVIDER=gmail \
  PMLE_IMAP_PASSWORD='app password' \
  PMLE_ALLOWED_SENDERS='me@example.com' PMLE_ADMIN=me@example.com PMLE_DKIM_REQUIRE_TO=1 \
  PMLE_WORKSPACE='~/workspace' PMLE_LOGIN=d PMLE_MODEL=xai/grok-4.7 \
  .local/bin/pi-my-last-email setup
```

All values:

- Mailbox: `PMLE_MAIL_IN` (imap, resend, postgres), `PMLE_MAIL_OUT` (smtp, resend, sendgrid), `PMLE_SENDGRID_API_KEY`, `PMLE_FROM_ADDRESS`, `PMLE_INBOUND_DB_URL`, `PMLE_INBOUND_TABLE`, `PMLE_AGENT_ADDRESS`, `PMLE_AGENT_NAME`, `PMLE_MAIL_PROVIDER` (gmail, fastmail, migadu, zoho, yandex, icloud, resend, other), `PMLE_IMAP_HOST`, `PMLE_IMAP_PORT`, `PMLE_IMAP_USER`, `PMLE_IMAP_PASSWORD`, `PMLE_IMAP_TLS`, `PMLE_IMAP_FOLDER`, `PMLE_SMTP_HOST`, `PMLE_SMTP_PORT`, `PMLE_SMTP_USER`, `PMLE_SMTP_PASSWORD`, `PMLE_SMTP_TLS`, `PMLE_RESEND_API_KEY`, `PMLE_EXTRA_AGENT_ADDRESSES`.
- Trust: `PMLE_ALLOWED_SENDERS`, `PMLE_ADMIN`, `PMLE_DKIM_REQUIRE_TO` (1 or 0), `PMLE_DKIM_SELECTORS`, `PMLE_MAX_AGE_HOURS`. In config.env only (no wizard question): `ADMINS`, `SPF_DOMAINS`, `SPF_RECEIVER` (README, Security model).
- Workspace: `PMLE_WORKSPACE`, `PMLE_WORKSPACE_REPO` (git URL to clone when the folder is empty), `PMLE_SYNC_REPOS` (comma-separated), `PMLE_SYNC_ALLOW_MAIN`.
- Model: `PMLE_LOGIN` = e (later, by mail: `/connect`; the default and the simplest), a (subscription sign-in in the terminal, needs `PMLE_PROVIDER` and the human), b (API key: `PMLE_KEY_VAR`, `PMLE_KEY_VALUE`), c (Claude subscription through Claude Code; needs the human), d (skip: Pi already has a login). Then `PMLE_MODEL`, `PMLE_FALLBACK_MODEL`, `PMLE_MODEL_ALIASES`.
- Other: `PMLE_PEOPLE` (names for the prompt: `Ann=ann@example.com`), `PMLE_NOTIFY_EACH`, `PMLE_SESSIONS_DIR`, `PMLE_INBOX_DIR`, `PMLE_TELEGRAM_BOT_TOKEN`, `PMLE_TELEGRAM_CHAT_ID`, `PMLE_SIGNATURE`, `PMLE_POLL`, `PMLE_WORKERS`, `PMLE_TURN_HOURS`, `PMLE_EXTRA_PATH`.

A subscription sign-in (a or c) is interactive: run `sudo -iu agent .local/bin/pi-my-last-email login` in a terminal that the human can see, or give the human that command.

Check: the setup prints `ok` lines from `check`. Each `FAIL` line names the problem. "MODEL is empty" is expected when the human connects the model by mail (step 5).

## 4. Move the human's setup (on the human's machine)

```bash
npx pi-my-last-email export --to user@host --dry-run      # show the list to the human
npx pi-my-last-email export --to user@host --secret <path> --agent-env <file> --sync-repo <url>=~/workspace
```

Ask the human to confirm the list from `--dry-run` before the real export. Without npm: `bash <(curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/bin/pi-my-last-email) export ...`.

Check: the import prints `Imported into /home/agent` and maybe a list of paths that do not exist. Fix each path or tell the human.

## 5. Verify end to end

1. Ask the human to mail `/connect` to the agent address, follow the link in the reply, then mail `/model <provider/model>` from the list. Then `sudo -iu agent .local/bin/pi-my-last-email check --turn`: every line `ok`, the test turn says OK.
2. `sudo -iu agent .local/bin/pi-my-last-email status`: active (running).
3. Ask the human to send one mail from an allowed address to the agent address. Expect "Accepted" within one minute, then the report.
4. `sudo -iu agent .local/bin/pi-my-last-email logs`: events `request`, then `replied`. A `dropped` event gives the reason.

## Do not

- Do not put a password or key in a git repo, a README or a log.
- Do not add an address to `ALLOWED_SENDERS` that the human did not give.
- Do not set `SYNC_ALLOW_MAIN=1` unless the human asks for it.
- Do not send mail to anyone except the human during the setup.
