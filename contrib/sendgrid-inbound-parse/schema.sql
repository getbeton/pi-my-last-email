-- Inbound table for MAIL_IN=postgres. The webhook (index.ts) writes one row per mail; the bridge reads new rows,
-- sets processed_at and clears raw (the raw MIME can hold a key), then writes result.
create table if not exists inbound (
  id           bigserial primary key,
  received_at  timestamptz not null default now(),
  envelope     text,           -- SendGrid "envelope" JSON: {"to": [...], "from": "..."}
  dkim         text,           -- SendGrid's own DKIM result, for the log only (the bridge checks DKIM itself)
  spf          text,
  raw          text,           -- full MIME (Inbound Parse option "Send raw"); null after processing
  processed_at timestamptz,
  result       text            -- "accepted", "dropped: <reason>", "error: <...>"
);
create index if not exists inbound_new on inbound (id) where processed_at is null;

-- Login role for the bridge: read and update this table only. Run once, with your own password:
-- create role pmle_bridge login password '...';
-- grant select, update on inbound to pmle_bridge;
