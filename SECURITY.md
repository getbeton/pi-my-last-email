# Security

## Report a vulnerability

Do not open a public issue for a security problem.

1. Go to the [Security tab](https://github.com/getbeton/pi-my-last-email/security) of this repository.
2. Click **Report a vulnerability**.
3. Give the steps to reproduce the problem and what an attacker can get.

We tell you when the fix is live.

## Scope

- The code in this repository: the installer, the CLI, the mail bridge and the trust check, the export and import, the git sync, and the webhook in `contrib/`.
- A way to make the agent run a task from a mail that is not from an allowed sender is in scope, and so is a way to read a key from the bridge without a shell on the server.

Out of scope: prompt injection through content that an allowed sender forwards or attaches (README, "Security model"), and problems in Pi, in Claude Code or in a model provider. Report those to their owners.
