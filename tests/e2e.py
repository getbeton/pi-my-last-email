#!/usr/bin/env python3
"""End-to-end test of the bridge with a local IMAP server (pymap), a local SMTP server (aiosmtpd) and real DKIM
signatures (a test key; DNS answers come from a file). Pi is faked (PMLE_FAKE_PI=1): no model is called.

    python -m venv /tmp/v && /tmp/v/bin/pip install -r bridge/requirements.txt pymap aiosmtpd
    /tmp/v/bin/python tests/e2e.py

Cases: a signed mail from an allowed sender -> "Accepted" + report in the thread; a reply in the thread -> the same
session; replay of the same Message-ID, a changed body, an unknown sender, an auto-reply, a mail to another address,
a signature that does not cover To -> dropped; first line "/fast" -> model alias.
"""
import base64, re, email, email.policy, imaplib, json, os, shutil, socket, subprocess, sys, tempfile, time
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import dkim
from aiosmtpd.controller import Controller
from aiosmtpd.smtp import AuthResult, LoginPassword

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT, OWNER, STRANGER = "agent@agent.test", "owner@owner.test", "eve@evil.test"


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Sink:
    def __init__(self):
        self.msgs = []

    async def handle_DATA(self, server, session, envelope):
        self.msgs.append(email.message_from_bytes(envelope.content, policy=email.policy.default))
        return "250 OK"


def main():
    tmp = tempfile.mkdtemp(prefix="pmle-e2e-")
    priv = subprocess.run(["openssl", "genrsa", "2048"], capture_output=True, check=True).stdout
    pub = base64.b64encode(subprocess.run(["openssl", "rsa", "-pubout", "-outform", "DER"], input=priv, capture_output=True,
                                          check=True).stdout).decode()
    dns_file = os.path.join(tmp, "dns.json")
    json.dump({"s1._domainkey.owner.test.": f"v=DKIM1; k=rsa; p={pub}", "s1._domainkey.evil.test.": f"v=DKIM1; k=rsa; p={pub}"}, open(dns_file, "w"))

    imap_port, smtp_port = free_port(), free_port()
    imapd = subprocess.Popen([os.path.join(os.path.dirname(sys.executable), "pymap"), "--host", "127.0.0.1", "--port", str(imap_port), "--no-tls", "dict",
                              "--demo-user", AGENT, "--demo-password", "pw"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sink = Sink()
    smtpd = Controller(sink, hostname="127.0.0.1", port=smtp_port, auth_require_tls=False,
                       authenticator=lambda server, session, envelope, mech, data: AuthResult(
                           success=isinstance(data, LoginPassword) and data.password == b"pw"))
    smtpd.start()
    time.sleep(1.5)

    conf = os.path.join(tmp, "config")
    os.makedirs(conf, mode=0o700)
    open(os.path.join(conf, "config.env"), "w").write("\n".join([
        f"AGENT_ADDRESS={AGENT}", "AGENT_NAME=Test Pi", "MAIL_IN=imap", "MAIL_OUT=smtp",
        "IMAP_HOST=127.0.0.1", f"IMAP_PORT={imap_port}", "IMAP_TLS=none", f"IMAP_USER={AGENT}", "IMAP_PASSWORD=pw",
        "SMTP_HOST=127.0.0.1", f"SMTP_PORT={smtp_port}", "SMTP_TLS=none",
        f"ALLOWED_SENDERS={OWNER}, boss@owner.test", "POLL=1", "MODEL=test/default", "MODEL_ALIASES=fast=test/fast",
        f"WORKSPACE={tmp}/ws", ""]))
    env = {**os.environ, "PMLE_CONFIG_DIR": conf, "PMLE_DATA_DIR": f"{tmp}/data", "PMLE_STATE_DIR": f"{tmp}/state",
           "PMLE_FAKE_PI": "1", "PMLE_TEST_DKIM_DNS": dns_file, "PI_CODING_AGENT_DIR": f"{tmp}/pi-agent"}
    log = open(os.path.join(tmp, "bridge.log"), "w")
    bridge = subprocess.Popen([sys.executable, os.path.join(ROOT, "bridge/bridge.py")], env=env, stdout=log, stderr=subprocess.STDOUT)

    def events():
        return [json.loads(l) for l in open(os.path.join(tmp, "bridge.log")) if l.startswith("{")]

    def wait(pred, secs=20):
        end = time.time() + secs
        while time.time() < end:
            if pred():
                return True
            time.sleep(0.3)
        return False

    def mail(frm, to=AGENT, subject="Task", body="Do the thing.", refs=None, headers=None, sign=("from", "to", "subject", "date", "message-id"), sel=b"s1"):
        m = EmailMessage()
        m["From"], m["To"], m["Subject"], m["Date"] = frm, to, subject, formatdate()
        m["Message-ID"] = make_msgid(domain=frm.split("@")[1])
        if refs:
            m["In-Reply-To"], m["References"] = refs[-1], " ".join(refs)
        for k, v in (headers or {}).items():
            m[k] = v
        m.set_content(body)
        raw = m.as_bytes(policy=email.policy.SMTP)
        sig = dkim.sign(raw, sel, frm.split("@")[1].encode(), priv, include_headers=[h.encode() for h in sign])
        return sig + raw, m["Message-ID"]

    def deliver(raw):
        c = imaplib.IMAP4("127.0.0.1", imap_port)
        c.login(AGENT, "pw")
        c.append("INBOX", None, None, raw)
        c.logout()

    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name}{': ' + detail if detail and not ok else ''}")

    try:
        check("bridge sets the IMAP cursor", wait(lambda: any(e["event"] == "imap_cursor" for e in events())))
        # 1. signed mail from the owner
        raw, mid = mail(OWNER, body="Please list the files.\n\n-- \nOwner")
        deliver(raw)
        check("ack + report sent", wait(lambda: len(sink.msgs) >= 2), f"{len(sink.msgs)} mails")
        ack, rep = sink.msgs[0], sink.msgs[1]
        check("ack is an auto-reply in the thread", ack["In-Reply-To"] == mid and ack["Auto-Submitted"] == "auto-replied")
        check("ack carries the signature", "Sent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>" in ack.get_body().get_content())
        check("report replies in the thread", rep["In-Reply-To"] == mid and rep["Subject"] == "Re: Task" and rep["To"] == OWNER)
        body = rep.get_body().get_content()
        check("report holds the Pi answer + signature", "[fake Pi]" in body and "Please list the files." in body and "Sent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>" in body)
        sid = next(e["session"] for e in events() if e["event"] == "request")
        # 2. reply in the thread -> same session, quote removed, model alias
        raw2, mid2 = mail(OWNER, subject="Re: Task", body=f"/fast Now count them.\n\nOn Mon, someone wrote:\n> old text",
                          refs=[mid, rep["Message-ID"]])
        # the fake Pi writes no session file, so make one: the bridge then treats the thread as known
        os.makedirs(f"{tmp}/data/sessions", exist_ok=True)
        open(f"{tmp}/data/sessions/x_{sid}.jsonl", "w").close()
        deliver(raw2)
        check("reply handled", wait(lambda: len(sink.msgs) >= 4), f"{len(sink.msgs)} mails")
        reqs = [e for e in events() if e["event"] == "request"]
        check("same session for the reply", len(reqs) == 2 and reqs[1]["session"] == sid)
        b2 = sink.msgs[3].get_body().get_content()
        check("model alias /fast used", "model test/fast" in b2, b2[:200])
        check("quote removed, alias line removed", "old text" not in b2 and "Now count them." in b2 and "/fast Now" not in b2)
        # a reply that forwards a mail: the forwarded part is new text and stays; an Outlook quote header ends the text
        raw_f, _ = mail(OWNER, subject="Re: Task", refs=[mid, rep["Message-ID"]],
                        body="See the mail below.\n\n---------- Forwarded message ---------\nFrom: Carol <carol@x.test>\nDate: Mon\n\nThe numbers are 7 and 9.")
        deliver(raw_f)
        check("forward handled", wait(lambda: len(sink.msgs) >= 6), f"{len(sink.msgs)} mails")
        bf_ = sink.msgs[5].get_body().get_content()
        check("forwarded text kept in a reply", "The numbers are 7 and 9." in bf_ and "carol@x.test" in bf_, bf_[:400])
        raw_o, _ = mail(OWNER, subject="Re: Task", refs=[mid, rep["Message-ID"]],
                        body="Short answer.\n\nFrom: Pi <agent@agent.test>\nSent: Monday\nSubject: Re: Task\n\nold report text")
        deliver(raw_o)
        check("Outlook-style reply handled", wait(lambda: len(sink.msgs) >= 8), f"{len(sink.msgs)} mails")
        bo_ = sink.msgs[7].get_body().get_content()
        check("Outlook quote header ends the new text", "Short answer." in bo_ and "old report text" not in bo_, bo_[:400])
        n = len(sink.msgs)
        # 3. drops
        deliver(raw)                                                       # replay
        tampered = raw.replace(b"Please list the files.", b"Please delete the files.")
        tampered = tampered.replace(mid.encode(), make_msgid(domain="owner.test").encode())
        deliver(tampered)                                                  # body changed (and a new Message-ID)
        deliver(mail(STRANGER)[0])                                         # sender not allowed (valid DKIM for evil.test)
        deliver(mail(OWNER, headers={"Auto-Submitted": "auto-replied"})[0])  # auto-reply
        deliver(mail(OWNER, to="someone@else.test")[0])                    # not addressed to the agent
        deliver(mail(OWNER, sign=("from", "subject", "date", "message-id"))[0])   # DKIM does not cover To
        signed_to_bob, _ = mail(OWNER, to="bob@else.test")                    # a real mail to Bob ...
        deliver(b"To: " + AGENT.encode() + b"\r\n" + signed_to_bob)         # ... with an extra To on top
        cc_raw, _ = mail(OWNER, to="bob@else.test", sign=("from", "to", "subject", "date", "message-id"))
        deliver(cc_raw.replace(b"\r\nSubject:", b"\r\nCc: " + AGENT.encode() + b"\r\nSubject:", 1))  # unsigned Cc
        deliver(mail(OWNER, sign=("from", "to", "subject"))[0])               # Date and Message-ID not signed
        ok = wait(lambda: sum(e["event"] == "dropped" for e in events()) >= 9)
        reasons = [e["reason"] for e in events() if e["event"] == "dropped"]
        check("9 bad mails dropped", ok, str(reasons))
        for want in ("Message-ID seen before", "no valid DKIM", "sender not in ALLOWED_SENDERS", "auto-reply", "not addressed to the agent",
                     "over From, Date, Message-ID and To", "more than one to header", "in a signed header"):
            check(f"drop reason: {want}", any(want in r for r in reasons), str(reasons))
        time.sleep(2)
        # dropped mail from an allowed sender -> one notice to ADMIN (none set) -> no extra mail
        check("no reply to a dropped mail", len(sink.msgs) == n, f"{len(sink.msgs) - n} extra")
        # 4. bridge.py send -> a reply to it opens a session
        bf = os.path.join(tmp, "body.txt"); open(bf, "w").write("Hello from the agent.")
        out = subprocess.run([sys.executable, os.path.join(ROOT, "bridge/bridge.py"), "send", "--to", OWNER, "--subject", "Hi",
                              "--body-file", bf], env=env, capture_output=True, text=True)
        bad = subprocess.run([sys.executable, os.path.join(ROOT, "bridge/bridge.py"), "send", "--to", STRANGER, "--subject", "Hi",
                              "--body-file", bf], env=env, capture_output=True, text=True)
        check("send to an allowed address", out.returncode == 0 and wait(lambda: len(sink.msgs) == n + 1), out.stderr)
        check("send to another address refused", bad.returncode != 0 and "not in ALLOWED_SENDERS" in bad.stderr)
        sent_id = sink.msgs[-1]["Message-ID"]
        raw3, _ = mail(OWNER, subject="Re: Hi", body="Thanks, here is a task.\n\nOn Tue, Test Pi wrote:\n> Hello from the agent.", refs=[sent_id])
        deliver(raw3)
        check("reply to an agent mail runs", wait(lambda: len(sink.msgs) >= n + 3))
        b3 = sink.msgs[-1].get_body().get_content()
        check("first reply keeps the quote (context)", "Hello from the agent." in b3, b3[:300])
        # 5. commands: no model, /connect list, API key, link + code, device code, /models, /model
        if shutil.which("pi"):
            cf = os.path.join(conf, "config.env")
            text_cf = open(cf).read().replace("MODEL=test/default\n", "")
            open(cf, "w").write(text_cf)

            def ask(body, refs=None, subject="Setup"):
                k = len(sink.msgs)
                raw, mid = mail(OWNER, subject=subject, body=body, refs=refs)
                deliver(raw)
                ok = wait(lambda: len(sink.msgs) > k, 90)
                if ok and os.environ.get("PMLE_E2E_SHOW"):
                    print(f"----- {body[:40]!r} ->\n{sink.msgs[-1].get_body().get_content()}\n-----")
                return (sink.msgs[-1].get_body().get_content() if ok else ""), mid, (sink.msgs[-1]["Message-ID"] if ok else None)

            b, _, _ = ask("Please do a task.")
            check("no model -> /connect hint", "no model yet" in b and "/connect" in b, b[:200])
            b, _, _ = ask("/connect")
            check("/connect lists providers", "/connect openai-codex" in b and "/connect claude" in b, b[:300])
            key_body = "/connect deepseek sk-test0000000000000000000000"
            b, mid, _ = ask(key_body)
            check("/connect with an API key", "Connected: deepseek" in b and "deepseek/" in b, b[:400])
            im = imaplib.IMAP4("127.0.0.1", imap_port); im.login(AGENT, "pw"); im.select("INBOX")
            left = im.search(None, "HEADER", "Message-ID", mid)[1][0]
            im.logout()
            check("mail with the key deleted from the mailbox", left == b"", str(left))
            check("key not in the log", "sk-test0000" not in open(os.path.join(tmp, "bridge.log")).read())
            b, _, rid = ask("/connect anthropic")
            url = re.search(r"https://claude\.ai/oauth/authorize\?\S+", b)
            check("/connect anthropic mails the whole sign-in link", bool(url) and "state=" in url.group() and "code_challenge=" in url.group(), b[:500])
            b, _, _ = ask("wrongcode#wrongstate", refs=[rid], subject="Re: Setup")
            check("a wrong code is refused", "did not work" in b, b[:400])
            b, _, _ = ask("/connect xai")
            check("/connect xai mails a device code", "accounts.x.ai" in b and "code" in b.lower(), b[:400])
            b, _, _ = ask("/connect openai-codex")
            check("a new /connect replaces the old one", "auth.openai.com" in b, b[:400])
            time.sleep(3)
            b, _, _ = ask("/models")
            mods = re.findall(r"^deepseek/\S+", b, re.M)
            check("/models lists the connected provider", bool(mods), b[:300])
            if mods:
                b, _, _ = ask(f"/model {mods[0]}")
                check("/model sets the default", f"Default model is now {mods[0]}" in b and f"MODEL={mods[0]}" in open(cf).read(), b[:200])
            b, _, _ = ask("/model nosuch/model")
            check("/model refuses a model without a login", "is not ready" in b, b[:200])
            n2 = len(sink.msgs)
            time.sleep(3)
            check("no stray mail from the replaced xai login", len(sink.msgs) == n2, f"{len(sink.msgs) - n2} extra")
        else:
            print("SKIP commands: no pi on PATH")
    finally:
        bridge.terminate(); bridge.wait(10)
        imapd.terminate(); smtpd.stop()
        print(f"\n{sum(results)}/{len(results)} passed. Log: {tmp}/bridge.log")
    if all(results):
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
