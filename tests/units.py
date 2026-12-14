#!/usr/bin/env python3
"""Unit tests without a network: SendGrid request body, Resend request body, "!command" values, Postgres inbound.

    /tmp/v/bin/python tests/units.py                       # Postgres part runs when PMLE_TEST_PG_URL is set
    PMLE_TEST_PG_URL=postgresql://user@localhost:5432/postgres /tmp/v/bin/python tests/units.py
"""
import importlib.util, json, os, sys, tempfile, uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="pmle-units-")
os.environ.update(PMLE_CONFIG_DIR=f"{tmp}/conf", PMLE_DATA_DIR=f"{tmp}/data", PMLE_STATE_DIR=f"{tmp}/state")
os.makedirs(f"{tmp}/conf")
spec = importlib.util.spec_from_file_location("bridge", os.path.join(ROOT, "bridge/bridge.py"))
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} {name}{': ' + str(detail) if detail and not ok else ''}")


def config(**kv):
    open(bridge.CONFIG, "w").write("".join(f"{k}={v}\n" for k, v in kv.items()))


sent = []


class Resp:
    def read(self):
        return b"{}"

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def fake_urlopen(req, timeout=None):
    sent.append((req.full_url, dict(req.header_items()), json.loads(req.data)))
    return Resp()


bridge.urllib.request.urlopen = fake_urlopen

# SendGrid: From = FROM_ADDRESS, Reply-To = agent address, our Message-ID, threading headers, no tracking
config(AGENT_ADDRESS="agent@in.example.com", FROM_ADDRESS="agent@example.com", AGENT_NAME="Ex Agent", MAIL_OUT="sendgrid",
       SENDGRID_API_KEY="!echo SG.test-key")
c = bridge.cfg()
check("!command value resolved", c["SENDGRID_API_KEY"] == "SG.test-key", c["SENDGRID_API_KEY"])
att = os.path.join(tmp, "a.txt"); open(att, "w").write("hello")
mid = bridge.send_mail(c, ["boss@example.com"], "Re: Task", "Report text", cc=["x@example.com"], reply_to_msgid="<m1@example.com>",
                       refs=["<m0@example.com>"], files=[att])
url, headers, body = sent[-1]
check("SendGrid endpoint", url == "https://api.sendgrid.com/v3/mail/send")
check("SendGrid auth header", headers.get("Authorization") == "Bearer SG.test-key")
check("From is FROM_ADDRESS", body["from"] == {"email": "agent@example.com", "name": "Ex Agent"})
check("Reply-To is the agent address", body["reply_to"]["email"] == "agent@in.example.com")
check("Message-ID set and returned", body["headers"]["Message-ID"] == mid and mid.endswith("@example.com>"))
check("threading headers", body["headers"]["In-Reply-To"] == "<m1@example.com>" and body["headers"]["References"] == "<m0@example.com> <m1@example.com>")
check("signature added with the repo link", body["content"][0]["value"].endswith("\n\n-- \nSent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>"))
check("attachment base64", body["attachments"][0]["filename"] == "a.txt" and body["attachments"][0]["content"] == "aGVsbG8=")
check("tracking off", body["tracking_settings"]["click_tracking"]["enable"] is False and body["tracking_settings"]["open_tracking"]["enable"] is False)
check("cc kept", body["personalizations"][0]["cc"] == [{"email": "x@example.com"}])
bridge.send_mail(c, ["boss@example.com"], "notice", "text", auto=True)
_, _, body = sent[-1]
check("auto mail: Auto-Submitted, no signature", body["headers"]["Auto-Submitted"] == "auto-replied" and "Sent from" not in body["content"][0]["value"])
bridge.send_mail(c, ["boss@example.com"], "Re: Task", "Accepted.", auto=True, sign=True)
_, _, body = sent[-1]
check("Accepted reply: Auto-Submitted and signature", body["headers"]["Auto-Submitted"] == "auto-replied" and body["content"][0]["value"].endswith("Sent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>"))
check("agent addresses include FROM_ADDRESS", bridge.agent_addresses(c) == {"agent@in.example.com", "agent@example.com"})

# Resend: no custom Message-ID, Reply-To when FROM differs
config(AGENT_ADDRESS="agent@example.com", MAIL_IN="resend", RESEND_API_KEY="re_test")
c = bridge.cfg()
bridge.send_mail(c, ["boss@example.com"], "Re: x", "text", reply_to_msgid="<m1@example.com>")
url, headers, body = sent[-1]
check("Resend endpoint and default MAIL_OUT", url == "https://api.resend.com/emails" and c["MAIL_OUT"] == "resend")
check("Resend: no Message-ID header", "Message-ID" not in body["headers"] and body["headers"]["In-Reply-To"] == "<m1@example.com>")

# PEOPLE and aliases
config(AGENT_ADDRESS="a@example.com", PEOPLE="Ann=Ann@example.com, Bob = bob@example.com", MODEL_ALIASES="main=x/a, grok=xai/grok")
c = bridge.cfg()
check("PEOPLE map", bridge.people(c) == {"ann@example.com": "Ann", "bob@example.com": "Bob"}, bridge.people(c))
check("MODEL_ALIASES map", bridge.aliases(c) == {"main": "x/a", "grok": "xai/grok"})
check("secret shapes hidden", bridge.clean("key sk-abc123456789012345 ok") == "key [hidden] ok")

# Postgres inbound (needs a database)
pg = os.environ.get("PMLE_TEST_PG_URL")
if pg:
    import psycopg
    db_name = f"pmle_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(pg, autocommit=True) as admin:
        admin.execute(f"create database {db_name}")
    url = pg.rsplit("/", 1)[0] + "/" + db_name
    try:
        with psycopg.connect(url, autocommit=True) as db:
            db.execute(open(os.path.join(ROOT, "contrib/sendgrid-inbound-parse/schema.sql")).read().split("-- Login role")[0])
            db.execute("insert into inbound (raw) values (%s), (%s)", ("From: a@b\r\n\r\nhi", "From: c@d\r\n\r\nho"))
        config(AGENT_ADDRESS="a@example.com", MAIL_IN="postgres", INBOUND_DB_URL=url)
        c = bridge.cfg()
        got = list(bridge.pg_fetch(c, {}))
        check("postgres: two new rows", [r for r, _ in got] == ["pg-1", "pg-2"] and got[0][1].startswith(b"From: a@b"), got)
        check("postgres: nothing new on the next poll", list(bridge.pg_fetch(c, {})) == [])
        bridge.pg_result(c, "pg-1", "accepted")
        with psycopg.connect(url) as db:
            row = db.execute("select raw, processed_at is not null, result from inbound where id = 1").fetchone()
        check("postgres: raw cleared, row marked, result stored", row == (None, True, "accepted"), row)
    finally:
        with psycopg.connect(pg, autocommit=True) as admin:
            admin.execute(f"drop database {db_name}")
else:
    print("SKIP postgres: set PMLE_TEST_PG_URL")

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
