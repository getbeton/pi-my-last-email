#!/usr/bin/env python3
"""Unit tests without a network: SendGrid request body, Resend request body, "!command" values, Postgres inbound.

    /tmp/v/bin/python tests/units.py                       # Postgres part runs when PMLE_TEST_PG_URL is set
    PMLE_TEST_PG_URL=postgresql://user@localhost:5432/postgres /tmp/v/bin/python tests/units.py
"""
import importlib.util, json, os, shutil, sys, tempfile, uuid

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

# SPF_DOMAINS: the receiver's Received-SPF above its own Received header; nothing a sender writes below it counts
import email as _email, email.policy as _policy
def mail(top):
    return _email.message_from_string(top + "From: Ann <ann@nodkim.test>\nTo: a@example.com\nSubject: s\n\nhi\n", policy=_policy.default)
RCV = "Received: from mx.nodkim.test (1.2.3.4) by receive.example.net (MTA) for <a@example.com>; Mon, 21 Dec 2026 09:08:37 +0000\n"
SPF = "Received-SPF: pass (receive.example.net: domain of nodkim.test designates 1.2.3.4 as permitted sender) client-ip=1.2.3.4; envelope-from=ann@nodkim.test; helo=mx\n"
config(AGENT_ADDRESS="a@example.com", ALLOWED_SENDERS="ann@nodkim.test", SPF_DOMAINS="nodkim.test", SPF_RECEIVER="receive.example.net")
c = bridge.cfg()
check("spf: pass above the receiver's Received", bridge.spf_ok(c, mail(SPF + RCV), "ann@nodkim.test"))
check("spf: a pass below the receiver's Received is ignored", not bridge.spf_ok(c, mail(RCV + SPF), "ann@nodkim.test"))
check("spf: softfail rejected", not bridge.spf_ok(c, mail(SPF.replace(": pass (", ": softfail (") + RCV), "ann@nodkim.test"))
check("spf: other receiver rejected", not bridge.spf_ok(c, mail(SPF.replace("(receive.example.net:", "(evil.net:") + RCV), "ann@nodkim.test"))
check("spf: other envelope domain rejected", not bridge.spf_ok(c, mail(SPF.replace("envelope-from=ann@nodkim.test", "envelope-from=x@evil.test") + RCV), "ann@nodkim.test"))
check("spf: top Received not from the receiver", not bridge.spf_ok(c, mail(SPF + RCV.replace("by receive.example.net", "by evil.net")), "ann@nodkim.test"))
check("spf: domain not in SPF_DOMAINS", not bridge.spf_ok({**c, "SPF_DOMAINS": "other.test"}, mail(SPF + RCV), "ann@nodkim.test"))
check("spf: off without SPF_RECEIVER", not bridge.spf_ok({**c, "SPF_RECEIVER": ""}, mail(SPF + RCV), "ann@nodkim.test"))

# ADMINS: commands and model aliases only from admins; the prompt names the role
config(AGENT_ADDRESS="a@example.com", ALLOWED_SENDERS="boss@example.com, user@example.com", ADMINS="boss@example.com",
       MODEL="x/a", MODEL_ALIASES="grok=xai/grok", INBOX_DIR=f"{tmp}/inbox", SESSIONS_DIR=f"{tmp}/sessions")
replies, ran = [], []
bridge.verify = lambda c, raw, msg: ((getaddresses_first(msg)), None)
def getaddresses_first(msg):
    return bridge.getaddresses(msg.get_all("From", []))[0][1].lower()
bridge.reply = lambda c, st, r, text, files=(), auto=False, sign=None: replies.append((r["sender"], text))
bridge.command = lambda c, st, rid, r, text: text.split()[0] in ("/connect", "/model", "/models") and (ran.append(text) or True)
def handle(sender, body):
    raw = f"From: {sender}\nTo: a@example.com\nSubject: t\nMessage-ID: <{uuid.uuid4().hex}@x>\nDate: Mon, 21 Dec 2026 09:00:00 +0000\n\n{body}\n".encode()
    return bridge.handle("id", raw, bridge.load_state())
check("admins: default = all allowed", bridge.admins({"ALLOWED_SENDERS": "a@x.com"}) == {"a@x.com"})
out = handle("user@example.com", "/model xai/grok")
check("user: /model denied", out == "accepted: command denied" and not ran and "администратор" in replies[-1][1], (out, replies[-1:]))
out = handle("user@example.com", "/grok do it")
check("user: model alias denied", out == "accepted: command denied", out)
out = handle("boss@example.com", "/models")
check("admin: command runs", out == "accepted: command" and ran == ["/models"], (out, ran))
out = handle("user@example.com", "Привет, сделай отчёт")
check("user: task runs with role user", isinstance(out, tuple) and "Sender role: user" in out[1], out)
out = handle("boss@example.com", "/grok do it")
check("admin: alias works, role admin", isinstance(out, tuple) and "Sender role: admin" in out[1] and out[1].rstrip().endswith("do it"), out)

# ADMINS fails closed; inject keeps the thread sender's role; the alias of a mail is kept on the task
config(AGENT_ADDRESS="a@example.com", ALLOWED_SENDERS="boss@example.com, user@example.com", ADMINS="!true")
c = bridge.cfg()
check("admins: set but empty -> nobody", bridge.admins(c) == set() and c["ADMINS_SET"] == "1", (bridge.admins(c), c.get("ADMINS_SET")))
config(AGENT_ADDRESS="a@example.com", ALLOWED_SENDERS="boss@example.com, user@example.com", ADMINS="boss@example.com",
       MODEL="x/a", MODEL_ALIASES="grok=xai/grok", INBOX_DIR=f"{tmp}/inbox", SESSIONS_DIR=f"{tmp}/sessions")
st = bridge.load_state()
out = handle("user@example.com", "задача")
sid = out[0]["sid"]
st = bridge.load_state(); st["threads"]["<x@y>"] = sid; st["last"][sid] = out[0]; bridge.save_state(st)
os.makedirs(bridge.INJECT, exist_ok=True)
json.dump({"session": sid[:8], "text": "change the setup"}, open(os.path.join(bridge.INJECT, "1.json"), "w"))
got = list(bridge.injected(bridge.load_state()))
check("inject: user role kept", len(got) == 1 and "Sender role: user" in got[0][2] and "owner" not in got[0][2], got)
handle_admin = handle("boss@example.com", "ok")   # a new thread; put the admin into the user's thread by hand
st = bridge.load_state(); st["senders"][sid] = ["user@example.com", "boss@example.com"]; st["last"][sid] = handle_admin[0] | {"sid": sid}; bridge.save_state(st)
json.dump({"session": sid[:8], "text": "check"}, open(os.path.join(bridge.INJECT, "2.json"), "w"))
got = list(bridge.injected(bridge.load_state()))
check("inject: the lowest role of the thread wins", len(got) == 1 and "Sender role: user" in got[0][2], got)
out = handle("boss@example.com", "/grok do it")
check("alias stored on the task", out[0].get("alias") == "grok", out[0])
check("PMLE_STATE_DIR kept for the agent", bridge.pi_env(bridge.cfg()).get("PMLE_STATE_DIR") == os.environ["PMLE_STATE_DIR"])

# A task that waits in the queue survives a restart: main() starts it again from st["queued"]
st = bridge.load_state(); st["queued"] = {"q2": {"r": out[0], "prompt": "later mail", "t": 2}, "q1": {"r": out[0], "prompt": "the task", "t": 1}}
st["running"] = {"r0": out[0]}; bridge.save_state(st)
started = []
real_turn, real_sleep, real_fetch = bridge.turn, bridge.time.sleep, dict(bridge.FETCH)
bridge.turn = lambda st, rid, r, prompt, resume=False: started.append((rid, prompt))
class Stop(Exception): pass
def stop(_): raise Stop()
bridge.time.sleep = stop
bridge.FETCH[bridge.cfg()["MAIL_IN"]] = lambda c, st: iter(())
try:
    bridge.main()
except Stop:
    pass
bridge.time.sleep = real_sleep
real_sleep(0.5)   # the worker pool runs the turn
bridge.turn = real_turn; bridge.FETCH.update(real_fetch)
check("restart: stopped turn, then queued mail in order", started == [("r0", bridge.RESUME), ("q1", "the task"), ("q2", "later mail")], started)

# Attachments: WORKSPACE is a root; a file outside every root, or a symlink out of a root, is refused at read time
ws, out_dir = f"{tmp}/ws", tempfile.mkdtemp(prefix="pmle-out-", dir="/var/tmp")
os.makedirs(ws, exist_ok=True)
open(f"{ws}/r.txt", "w").write("ok"); open(f"{out_dir}/secret.txt", "w").write("secret")
os.symlink(f"{out_dir}/secret.txt", f"{ws}/link.txt")
roots = bridge.attach_roots({"WORKSPACE": ws})
check("attach: file in WORKSPACE", bridge.read_attachment(f"{ws}/r.txt", roots) == b"ok")
for name, path in (("attach: file outside the roots refused", f"{out_dir}/secret.txt"), ("attach: symlink out of WORKSPACE refused", f"{ws}/link.txt")):
    try:
        bridge.read_attachment(path, roots); check(name, False, "read")
    except PermissionError:
        check(name, True)
shutil.rmtree(out_dir)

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

# Apple Mail forward: the file sits in multipart/alternative > multipart/mixed (iter_attachments() misses it)
import email, email.policy
raw = (b"From: v@x\r\nSubject: Fwd\r\nMIME-Version: 1.0\r\nContent-Type: multipart/alternative; boundary=A\r\n\r\n"
       b"--A\r\nContent-Type: text/plain\r\n\r\nhello\r\n--A\r\nContent-Type: multipart/mixed; boundary=B\r\n\r\n"
       b"--B\r\nContent-Type: text/html\r\n\r\n<p>hello</p>\r\n--B\r\nContent-Type: text/plain\r\nContent-Disposition: attachment; filename=\"tree.ged\"\r\n\r\n0 HEAD\r\n"
       b"--B\r\nContent-Type: text/html\r\n\r\n<p>bye</p>\r\n--B--\r\n--A--\r\n")
m = email.message_from_bytes(raw, policy=email.policy.default)
config(AGENT_ADDRESS="a@example.com")
saved = bridge.save_attachments(bridge.cfg(), m, "s1")
check("attachments: file nested in multipart/alternative is saved", len(saved) == 1 and "tree.ged" in saved[0] and open(saved[0].split(" (")[0]).read().startswith("0 HEAD"), saved)
raw2 = (b"From: v@x\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=B\r\n\r\n--B\r\nContent-Type: text/plain\r\n\r\nbody\r\n"
        b"--B\r\nContent-Type: application/pdf\r\nContent-Disposition: attachment; filename=a.pdf\r\n\r\nPDF\r\n--B--\r\n")
saved2 = bridge.save_attachments(bridge.cfg(), email.message_from_bytes(raw2, policy=email.policy.default), "s2")
check("attachments: plain multipart/mixed still gives one file, body text is not a file", len(saved2) == 1 and "a.pdf" in saved2[0], saved2)

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
