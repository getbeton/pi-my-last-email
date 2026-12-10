---
name: pi-my-last-email
description: Put this Pi setup on a Linux server as an email agent (pi-my-last-email), move skills, Pi settings, keys and git repos to it, and operate it. Use when the user says "run my agent on a server", "email agent", "I want to email my Pi", "move my skills to the VPS", "set up pi-my-last-email", "the email agent does not answer", or asks to export the Pi setup to another machine.
---

# pi-my-last-email

The package holds an installer, a mail bridge and a CLI. The full guide for an installing agent is `AGENTS.md` in the package root (the folder two levels above this file). Read it before you act.

## Short path

1. Ask the human for: SSH `user@host` (with sudo), the agent mailbox address and app password, the allowed sender addresses, the model (subscription or API key), and the list of key files and repos to move. Ask in one message.
2. Install on the server:
   `ssh user@host 'curl -fsSL https://raw.githubusercontent.com/getbeton/pi-my-last-email/main/install.sh | sudo PMLE_NO_SETUP=1 bash'`
3. Run the setup without a terminal as the agent user, with `PMLE_NONINTERACTIVE=1` and `PMLE_*` values (AGENTS.md, step 3). Leave the model to the human: they mail `/connect` to the agent and follow the link.
4. On this machine: `pi-my-last-email export --to user@host --dry-run`, show the list to the human, then the same command without `--dry-run`.
5. Verify: `check --turn`, `status`, one real mail from the human, `logs`.

## Diagnose "the agent does not answer"

- `sudo -iu agent .local/bin/pi-my-last-email logs`: look for `dropped` (the reason is in the event), `poll_error` (mailbox login), `error`.
- `dropped ... no valid DKIM signature ... over From and To`: the sender's provider does not sign To (Microsoft 365). Set `DKIM_REQUIRE_TO=0` in `~/.config/pi-my-last-email/config.env`.
- `sender not in ALLOWED_SENDERS`: add the address there (no restart).
- No `request` event at all: the mail did not reach the mailbox, or it went to spam (IMAP reads only `IMAP_FOLDER`, default INBOX).
- Model errors: `pi-my-last-email check` shows `not_ready` for a model without a login. The human mails `/connect <provider>`, then `/model <provider/model>`.
- "The agent has no model yet": MODEL is empty. Same fix.

## Rules

- Do not search the disk for keys. Move only the paths that the human names.
- Do not put keys in a repo, a README or a log.
- Do not send mail to anyone except the human during the setup.
