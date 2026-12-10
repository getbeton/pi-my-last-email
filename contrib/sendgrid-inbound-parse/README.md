# SendGrid Inbound Parse -> Postgres

Use this when the agent mailbox is not a normal mailbox: SendGrid receives the mail for a subdomain, and this webhook writes the raw message into a Postgres table. The bridge reads the table (`MAIL_IN=postgres`). The server of the agent needs no open port.

1. Create the table: `psql "$DATABASE_URL" -f schema.sql`.
2. Deploy `index.ts` with `DATABASE_URL` and `PARSE_KEY` (16+ random characters). Check `GET /health`.
3. DNS: an MX record for the subdomain (for example `in.example.com`) to `mx.sendgrid.net`, priority 10.
4. SendGrid -> Settings -> Inbound Parse: host `in.example.com`, URL `https://<function>/?k=<PARSE_KEY>`, check "POST the raw, full MIME message". Leave the spam check off.
5. On the agent server, in `config.env`:

```
MAIL_IN=postgres
INBOUND_DB_URL=postgresql://pmle_bridge:...@host/db?sslmode=require
AGENT_ADDRESS=agent@in.example.com
MAIL_OUT=sendgrid
SENDGRID_API_KEY=SG....
FROM_ADDRESS=agent@example.com
```

SendGrid signs mail From your authenticated domain with its own DKIM keys. When the agent holds the SendGrid key, anyone with that key can sign "from" your people. Pin the real keys of your mail provider: `DKIM_SELECTORS=example.com=selector1,selector2` (Microsoft 365) or `example.com=google` (Google Workspace).

Known limit: the webhook reads the raw message as UTF-8 text. A mail with an 8-bit body in another charset (for example windows-1251 with `Content-Transfer-Encoding: 8bit`) changes in that step, its DKIM body hash fails, and the bridge drops it. Mail clients send base64 or quoted-printable in nearly all cases, so this is rare.
