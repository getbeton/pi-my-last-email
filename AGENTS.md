# Instructions for an AI agent that installs sent-from-my-pi

Your human asked you to put an email agent on a Linux server. Follow these steps in order. Each step has a check. Stop and ask the human only where this file says "ask".

## What you need from the human (ask once, all together)

1. SSH access to the server: `user@host`. The login must have sudo, or you install without root (step 2).
2. The agent mailbox: the address and an app password (or a Resend API key). It must be a mailbox that only the agent reads. Do not use the human's own mailbox.
3. The addresses that may give tasks (`ALLOWED_SENDERS`). Ask if any of them is on Microsoft 365 / Outlook (then `DKIM_REQUIRE_TO=0`).
4. The model: which subscription or API key. A subscription sign-in needs the human to open a link and paste a code; plan for that.
5. What to move from the human's machine: which key files (`--secret`), which env file for tools (`--agent-env`), which git repos (`--repo`, `--sync-repo`).

Do not search the human's disk for keys. Take only the paths that the human names.

## 1. Install (on the server)

```bash
ssh user@host 'curl -fsSL https://raw.githubusercontent.com/getbeton/sent-from-my-pi/main/install.sh | sudo SFMP_NO_SETUP=1 bash'
```

Check: the output ends with `Installed: <commit>` and `Next: sent-from-my-pi setup`.

Private repo: clone it on the server with the human's git access, then `sudo bash install.sh --no-setup --repo <clone URL>` from the clone.

## 2. Without root

```bash
ssh user@host 'curl -fsSL https://raw.githubusercontent.com/getbeton/sent-from-my-pi/main/install.sh | SFMP_NO_SETUP=1 bash'
```

The agent then runs as `user`. Systemd user services need linger: ask the human to run `sudo loginctl enable-linger user` once, or use `sent-from-my-pi run` with nohup.

## 3. Setup without a terminal

Run as the agent user (`sudo -iu agent`). Pass secrets through the environment of one command, not through a file in a repo:

```bash
sudo -iu agent env SFMP_NONINTERACTIVE=1 \
  SFMP_AGENT_ADDRESS=pi@example.com SFMP_AGENT_NAME="Pi" SFMP_MAIL_PROVIDER=gmail \
  SFMP_IMAP_PASSWORD='app password' \
  SFMP_ALLOWED_SENDERS='me@example.com' SFMP_ADMIN=me@example.com SFMP_DKIM_REQUIRE_TO=1 \
  SFMP_WORKSPACE='~/workspace' SFMP_LOGIN=d SFMP_MODEL=xai/grok-4.7 \
  .local/bin/sent-from-my-pi setup
```

All values:

- Mailbox: `SFMP_AGENT_ADDRESS`, `SFMP_AGENT_NAME`, `SFMP_MAIL_PROVIDER` (gmail, fastmail, migadu, zoho, yandex, icloud, resend, other), `SFMP_IMAP_HOST`, `SFMP_IMAP_PORT`, `SFMP_IMAP_USER`, `SFMP_IMAP_PASSWORD`, `SFMP_IMAP_TLS`, `SFMP_IMAP_FOLDER`, `SFMP_SMTP_HOST`, `SFMP_SMTP_PORT`, `SFMP_SMTP_USER`, `SFMP_SMTP_PASSWORD`, `SFMP_SMTP_TLS`, `SFMP_RESEND_API_KEY`, `SFMP_EXTRA_AGENT_ADDRESSES`.
- Trust: `SFMP_ALLOWED_SENDERS`, `SFMP_ADMIN`, `SFMP_DKIM_REQUIRE_TO` (1 or 0), `SFMP_DKIM_SELECTORS`, `SFMP_MAX_AGE_HOURS`.
- Workspace: `SFMP_WORKSPACE`, `SFMP_WORKSPACE_REPO` (git URL to clone when the folder is empty), `SFMP_SYNC_REPOS`, `SFMP_SYNC_ALLOW_MAIN`.
- Model: `SFMP_LOGIN` = a (subscription sign-in, needs `SFMP_PROVIDER` and the human), b (API key: `SFMP_KEY_VAR`, `SFMP_KEY_VALUE`), c (Claude subscription through Claude Code; needs the human), d (skip). Then `SFMP_MODEL`, `SFMP_FALLBACK_MODEL`, `SFMP_MODEL_ALIASES`.
- Other: `SFMP_TELEGRAM_BOT_TOKEN`, `SFMP_TELEGRAM_CHAT_ID`, `SFMP_SIGNATURE`, `SFMP_POLL`, `SFMP_WORKERS`, `SFMP_TURN_HOURS`, `SFMP_EXTRA_PATH`.

A subscription sign-in (a or c) is interactive: run `sudo -iu agent .local/bin/sent-from-my-pi login` in a terminal that the human can see, or give the human that command.

Check: the setup prints `ok` lines from `check`. Each `FAIL` line names the problem. A model `not_ready` line means that the login is missing.

## 4. Move the human's setup (on the human's machine)

```bash
npx sent-from-my-pi export --to user@host --dry-run      # show the list to the human
npx sent-from-my-pi export --to user@host --secret <path> --agent-env <file> --sync-repo <url>=~/workspace
```

Ask the human to confirm the list from `--dry-run` before the real export. Without npm: `bash <(curl -fsSL https://raw.githubusercontent.com/getbeton/sent-from-my-pi/main/bin/sent-from-my-pi) export ...`.

Check: the import prints `Imported into /home/agent` and maybe a list of paths that do not exist. Fix each path or tell the human.

## 5. Verify end to end

1. `sudo -iu agent .local/bin/sent-from-my-pi check --turn`: every line `ok`, the test turn says OK.
2. `sudo -iu agent .local/bin/sent-from-my-pi status`: active (running).
3. Ask the human to send one mail from an allowed address to the agent address. Expect "Accepted" within one minute, then the report.
4. `sudo -iu agent .local/bin/sent-from-my-pi logs`: events `request`, then `replied`. A `dropped` event gives the reason.

## Do not

- Do not put a password or key in a git repo, a README or a log.
- Do not add an address to `ALLOWED_SENDERS` that the human did not give.
- Do not set `SYNC_ALLOW_MAIN=1` unless the human asks for it.
- Do not send mail to anyone except the human during the setup.
