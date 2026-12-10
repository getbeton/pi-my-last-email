# pi-my-last-email

A full [Pi](https://pi.dev) coding agent on your own Linux server that you talk to by email. You write to the agent's address. It replies "Accepted", does the task with a shell, your skills and your keys, and sends one report to the same thread. Each email thread is one Pi session, so a reply continues the work.

Every report ends with "Sent from my Pi".

Status: private preview (v0.1.0). It is the generic version of two agents that run every day: one on a dev server (mail through Resend) and one on an AWS host (mail through SendGrid).

## How it works

```
you (any mail client) --mail--> agent mailbox (IMAP, or Resend inbound)
   bridge.py polls the mailbox (no open port on the server)
   -> trust check: allowed sender + DKIM signature of your domain + addressed to the agent + fresh + not a replay
   -> thread -> Pi session (In-Reply-To / References)
   -> "Accepted" reply, then `pi -p --mode json` in your workspace (4 h limit per turn)
   -> one reply with the report (SMTP, or Resend); "ATTACH: /path" lines become attachments
```

- One server, one owner. The agent runs as a normal user (default `agent`, no sudo).
- Any mailbox with IMAP and SMTP, or Resend.
- Any model that Pi can use: a subscription sign-in, an API key, or a Claude subscription through Claude Code.
- Your skills, Pi settings and keys come from your own machine with one `export` command.
- The workspace and other git repos can commit and push themselves every 15 minutes.

## Install

On a fresh Linux server (Ubuntu, Debian, Fedora, Alpine, Arch, openSUSE; x86_64 or arm64; 2 GB RAM is enough):

```bash
curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/install.sh | sudo bash
```

As root, the installer adds system packages and Node.js 24, makes the user `agent` with systemd linger, adds 4 GB swap when RAM is below 3 GB, installs Pi and a Python venv for that user, and starts the setup wizard. Without root it installs into your own `~/.local` and runs the same wizard.

Options: `--user NAME`, `--ref REF`, `--repo URL`, `--no-setup`, `--pi-version V` (or `PMLE_USER`, `PMLE_REF`, `PMLE_REPO`, `PMLE_NO_SETUP=1`, `PMLE_PI_VERSION`). Run the installer again to repair or update.

While the repository is private, clone it with your GitHub access and run `sudo bash install.sh --repo <your clone URL>` from the clone.

## Setup wizard

`pi-my-last-email setup` asks five things. Each answer goes to `~/.config/pi-my-last-email/config.env` (mode 600):

1. The agent mailbox. Use a new mailbox that only the agent reads. Presets: gmail, fastmail, migadu, zoho, yandex, icloud, resend, other.
2. Who may give tasks (your addresses) and where service notices go.
3. The workspace folder (optional: a git URL to clone into it).
4. The model: a subscription sign-in through Pi, an API key, a Claude subscription, or "skip" when Pi already has a login.
5. The service: a systemd user unit, then `check`, then an optional git sync timer.

An agent (or a script) can run the wizard without a terminal. Set `PMLE_NONINTERACTIVE=1` and `PMLE_<KEY>` for each value, for example:

```bash
PMLE_NONINTERACTIVE=1 PMLE_AGENT_ADDRESS=pi@example.com PMLE_MAIL_PROVIDER=fastmail \
PMLE_IMAP_PASSWORD=... PMLE_ALLOWED_SENDERS=me@example.com PMLE_LOGIN=b \
PMLE_KEY_VAR=OPENROUTER_API_KEY PMLE_KEY_VALUE=sk-or-... PMLE_MODEL=openrouter/<id from pi --list-models> \
pi-my-last-email setup
```

`AGENTS.md` lists every value.

## Mailbox

| Provider | Settings | Note |
|---|---|---|
| Gmail / Google Workspace | imap.gmail.com:993, smtp.gmail.com:465 | App password (2-step verification on) |
| Fastmail | imap.fastmail.com:993, smtp.fastmail.com:465 | App password |
| Migadu, Zoho, Yandex, iCloud | presets in the wizard | App password where the provider has one |
| Resend | `MAIL_IN=resend`, `MAIL_OUT=resend` | Your domain receives and sends through Resend. A reply to an agent-started mail (`send`) opens a new session; the quote keeps the context |
| Any other | IMAP 993 (TLS) or 143 (STARTTLS); SMTP 465 or 587 | `IMAP_TLS`, `SMTP_TLS`: ssl, starttls, none |
| Microsoft 365 as the agent mailbox | not supported in v0.1 | Microsoft turned off password login for IMAP/SMTP; OAuth is open work |

Senders on Microsoft 365 are supported: set `DKIM_REQUIRE_TO=0` (the wizard asks), because Microsoft's DKIM signature does not cover the To header. SMTP relays (SendGrid, Amazon SES, Postmark, Mailgun) work as `MAIL_OUT=smtp` with their SMTP settings.

## Model

Pi decides what works. `pi-my-last-email login` runs one of:

- Subscription sign-in: `pi auth login <provider> --no-browser` (ChatGPT / Codex, GitHub Copilot, SuperGrok, Google AI Ultra, Kimi, Meta). Open the link on any computer and paste the code back.
- API key: the key goes to `~/.config/pi-my-last-email/agent.env` as the provider variable (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `XAI_API_KEY`, and the others in Pi's `docs/providers.md`).
- Claude Pro/Max: Claude Code plus the Pi package `pi-claude-agent-sdk`; model `claude-bridge/claude-opus-5-5`. Anthropic permits this for your own use only. Do not let other people use an agent that runs on your Claude subscription.

`MODEL` is the default. `FALLBACK_MODEL` takes over when a turn stops on a usage limit. `MODEL_ALIASES="main=claude-bridge/claude-opus-5-5, grok=xai/grok-4.7"` lets a mail choose the model for its thread with a first line `/grok`.

## Use

- Write to the agent address from an allowed address. A new thread is a new session. A reply continues the session.
- Attachments go to `~/.local/share/pi-my-last-email/inbox/<session>/`; the agent gets their paths.
- The agent attaches files to its report with lines `ATTACH: /absolute/path` (25 MB in total).
- The agent starts a new mail to an allowed person with `pi-my-last-email send --to ... --subject ... --body-file ...`. A reply to it opens a session.
- From a shell on the server: `pi-my-last-email inject <session> "text"` runs a turn in that thread and mails the report there.
- Edit the agent's standing instructions in `~/.config/pi-my-last-email/system-prompt.md`. Put your own context in `AGENTS.md` in the workspace.

## Move your setup to the server (export / import)

Run this on your own machine (macOS or Linux; needs bash, tar, ssh and, for Pi settings, node):

```bash
npx pi-my-last-email export --to ubuntu@server --dry-run            # show what goes
npx pi-my-last-email export --to ubuntu@server \
  --secret ~/.config/gh/hosts.yml --secret ~/.secrets/openai.env \
  --agent-env ~/.secrets/agent-tools.env \
  --sync-repo git@github.com:me/notes.git=~/workspace \
  --repo git@github.com:me/scripts.git
```

What goes by default: `~/.pi/agent/{settings.json, models.json, AGENTS.md, extensions, prompts, skills, themes, mcp.json}`, `~/.agents/skills`, `~/.claude/skills`, every skill folder and local package that `settings.json` names. Symlinks are resolved. `.git`, `node_modules` and `__pycache__` stay out.

What goes only when you name it: `--secret PATH` (each key file; mode 600 on the server), `--include PATH` (any other file or folder in your home), `--agent-env FILE` (KEY=value lines for the agent shell), `--repo URL[=PATH]` (cloned on the server), `--sync-repo URL[=PATH]` (cloned and added to the git sync), `--with-pi-auth` (your Pi `auth.json`).

The export streams over SSH to `sudo -iu agent pi-my-last-email import -`. Nothing is written to disk on the way. Use `--as NAME` for another agent user, or `--out file.tgz` to make a file. The import puts the files in the agent's home, changes the absolute paths of your machine in Pi's JSON files to the server's home, installs the Pi packages from `settings.json`, and lists the paths that still do not exist.

Caution: when you copy `auth.json` with `--with-pi-auth`, the server and your machine share one refresh token. Some providers rotate refresh tokens, and then one of the two machines loses its login. A separate sign-in on the server (`pi-my-last-email login`) is safer.

## Git sync

`SYNC_REPOS` is a list of repo folders. Every 15 minutes (systemd timer) `pi-my-last-email sync` does this for each repo:

1. Stage all changes. When `gitleaks` is installed, scan them; a finding stops the commit and sends a notice.
2. Commit as `pi-my-last-email <agent address>`.
3. Fetch, rebase on the remote branch, push. A conflict stops the rebase and sends a notice; nothing is lost.

The repo must be on a branch other than `main` or `master` (for example `agent`), unless `SYNC_ALLOW_MAIN=1`. Reason: a push to the main branch of a code repo can start CI or a deploy. On your own machine, `git pull` that branch, or run the same `sync` command from a timer.

Git access on the server: a GitHub fine-grained token with "Contents: read and write" on the chosen repos, then `gh auth login --with-token` and `gh auth setup-git`. A deploy key works for one repo only.

## Security model

The agent has a shell. Treat the server as the agent's machine, not yours.

- A mail runs the agent only when all are true: one From address in `ALLOWED_SENDERS`; a valid DKIM signature with `d=` the From domain that covers From (and To/Cc, unless `DKIM_REQUIRE_TO=0`); the agent address in To or Cc; Date not older than 72 h; a Message-ID not seen before; not an auto-reply. The bridge checks DKIM itself on the raw message with dkimpy. It does not trust a header that a mail server added.
- `DKIM_SELECTORS="example.com=selector1,selector2"` accepts only these keys for a domain. Use it when a sending service (SendGrid, Mailchimp) can also sign for your domain and the agent holds that service's key.
- Mail that fails the check gets no reply. When the sender is allowed, the owner gets a notice with the reason.
- The server needs no open port. The bridge polls the mailbox.
- The agent shell gets `agent.env`, not `config.env`. But the agent runs as the same Unix user, so it can read the mailbox password in `config.env`. Use a mailbox that is only for the agent.
- Prompt injection: forwarded mail, attachments and web pages can carry instructions. The system prompt tells the agent to treat them as data. That is a request to the model, not a boundary. Give the server only the keys that the agent needs.
- Known limit: when `DKIM_REQUIRE_TO=0`, a person who got a real mail from you in the last 72 h can resend it to the agent. The body stays your text, and the reply goes to you.

## Operate

```bash
pi-my-last-email status | logs | start | stop | restart
pi-my-last-email check [--turn]       # config, mailbox login, SMTP login, model login; --turn runs one short turn
pi-my-last-email update               # git pull, venv upgrade, restart
pi --session-dir ~/.local/share/pi-my-last-email/sessions --session <id>    # open a thread's session in the Pi TUI
```

No systemd (containers, WSL): `nohup pi-my-last-email run >> ~/.local/state/pi-my-last-email/run.log 2>&1 &`.

A restart stops a running turn. The next start continues it in the same session with "check the real state, then continue", and sends a notice.

| What | Where |
|---|---|
| Code | `~/.local/share/pi-my-last-email/app` (`bridge/bridge.py`, `bin/pi-my-last-email`) |
| Config (mailbox, model, senders) | `~/.config/pi-my-last-email/config.env` (600) |
| Agent shell env (tool keys) | `~/.config/pi-my-last-email/agent.env` (600) |
| Agent instructions | `~/.config/pi-my-last-email/system-prompt.md` |
| Sessions, inbound attachments | `~/.local/share/pi-my-last-email/{sessions,inbox}` |
| State, log | `~/.local/state/pi-my-last-email/{state.json,log/YYYY-MM.jsonl}` |
| Units | `~/.config/systemd/user/pi-my-last-email{.service,-sync.service,-sync.timer}` |

## Config reference

`config.env` is KEY=value lines. The bridge reads it for each mail, so a change needs no restart (`WORKERS` needs one).

| Key | Default | What |
|---|---|---|
| `AGENT_ADDRESS`, `AGENT_NAME` | - , `Pi` | The agent mailbox and display name |
| `EXTRA_AGENT_ADDRESSES` | | Other addresses that reach the same mailbox (aliases) |
| `MAIL_IN`, `MAIL_OUT` | `imap`, `smtp` | `resend` for Resend |
| `IMAP_HOST`, `IMAP_PORT`, `IMAP_USER`, `IMAP_PASSWORD`, `IMAP_FOLDER`, `IMAP_TLS` | -, 993, address, -, INBOX, by port | |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_TLS` | -, 465, IMAP values, by port | |
| `RESEND_API_KEY` | | For `resend` |
| `ALLOWED_SENDERS` | | Addresses that may give tasks |
| `ADMIN` | | Service notices by mail |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | | Service notices to Telegram instead |
| `DKIM_REQUIRE_TO` | 1 | 0 for senders on Microsoft 365 |
| `DKIM_SELECTORS` | | `domain=sel1,sel2;domain2=sel` |
| `MAX_AGE_HOURS` | 72 | Older mail is dropped |
| `WORKSPACE` | `~/workspace` | The agent's working folder |
| `MODEL`, `FALLBACK_MODEL`, `MODEL_ALIASES` | | Pi model ids |
| `PI`, `EXTRA_PATH` | `pi` on PATH | |
| `POLL`, `WORKERS`, `TURN_HOURS` | 30, 2, 4 | Seconds between polls; threads at a time; hours per turn |
| `SIGNATURE` | `-- \nSent from my Pi` | Empty = no signature |
| `SYNC_REPOS`, `SYNC_ALLOW_MAIN` | | Git sync |

## Tests

```bash
python3 -m venv /tmp/v && /tmp/v/bin/pip install -r bridge/requirements.txt pymap aiosmtpd
/tmp/v/bin/python tests/e2e.py
```

The test starts a local IMAP server and SMTP server, signs mail with a test DKIM key, and runs the bridge with a fake Pi: 21 checks (thread mapping, model alias, quote removal, six kinds of dropped mail, agent-started mail).

## License

MIT. See `LICENSE`.
