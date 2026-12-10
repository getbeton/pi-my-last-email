#!/usr/bin/env python3
"""sent-from-my-pi bridge: a full Pi agent that you talk to by email. One email thread = one Pi session.

Flow for each new mail in the agent's mailbox (poll every POLL seconds):
1. Trust check on the raw message (the agent has a shell, so this is strict):
   - one From address, listed in ALLOWED_SENDERS;
   - a valid DKIM signature with d= equal to the From domain that covers From (and To/Cc if DKIM_REQUIRE_TO=1);
     optional selector pinning per domain (DKIM_SELECTORS);
   - the agent address in To or Cc; Date not older than MAX_AGE_HOURS; Message-ID not seen before;
   - no auto-reply (Auto-Submitted, Precedence), not from the agent itself.
2. Thread -> session: In-Reply-To / References map to a session; else a new session (uuid).
3. "Accepted" reply, then one Pi turn (`pi -p --mode json`). One turn at a time per thread, WORKERS threads at a time.
   A first line "/<alias>" (MODEL_ALIASES) selects the model for the thread. On a usage limit the turn goes on with
   FALLBACK_MODEL. After a restart the bridge continues each stopped turn in its session.
4. One reply with the agent's final message. Lines "ATTACH: /abs/path" in it become attachments.

Mail transports: MAIL_IN=imap|resend, MAIL_OUT=smtp|resend. Config: ~/.config/sent-from-my-pi/config.env (KEY=VALUE,
mode 600, read again for each mail: no restart after a change). The agent's own tool keys go to agent.env in the
same folder; the bridge passes that file (not config.env) to the agent shell.

CLI:  bridge.py                    run the service
      bridge.py send --to A [--cc B] --subject S --body-file F [--attach P]...
                                   a new mail from the agent to allowed senders only; a reply opens a session
      bridge.py inject SESSION TEXT a local message into a thread (the report goes by mail in that thread)
      bridge.py check              config, mailbox login, SMTP login, model credential (no mail is sent)
"""
import argparse, base64, concurrent.futures, email, email.policy, html, imaplib, json, os, re, shutil, signal, smtplib, ssl, subprocess, sys, threading, time, urllib.error, urllib.request, uuid
from email.message import EmailMessage
from email.utils import formataddr, formatdate, getaddresses, make_msgid, parsedate_to_datetime

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
CONF_DIR = os.environ.get("SFMP_CONFIG_DIR", os.path.join(HOME, ".config/sent-from-my-pi"))
CONFIG, AGENT_ENV = os.path.join(CONF_DIR, "config.env"), os.path.join(CONF_DIR, "agent.env")
DATA = os.environ.get("SFMP_DATA_DIR", os.path.join(HOME, ".local/share/sent-from-my-pi"))
STATE_DIR = os.environ.get("SFMP_STATE_DIR", os.path.join(HOME, ".local/state/sent-from-my-pi"))
STATE, LOGS = os.path.join(STATE_DIR, "state.json"), os.path.join(STATE_DIR, "log")
INJECT, NEW_THREADS = os.path.join(STATE_DIR, "inject"), os.path.join(STATE_DIR, "new-threads")
SESSIONS, INBOX = os.path.join(DATA, "sessions"), os.path.join(DATA, "inbox")
RESUME = ("The agent service restarted during your work on the last email in this thread, so your last tool call may not have "
          "finished. Check the real state first (files, git, running processes, what was already sent, uploaded or deployed). "
          "Then continue the task from the last email and finish it with the full report. Do not repeat an outside action that is done.")
LIMIT_RE = re.compile(r"rate.?limit|usage limit|429|quota|overloaded|limit reached", re.I)
ADDR_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
ATTACH_MAX = 25 * 1024 * 1024

lock = threading.RLock()   # re-entrant: log() takes it too
thread_locks = {}


# ---- config ----
def read_env(path):
    """KEY=value lines. The value is taken as is; one pair of matching outer quotes is removed (hand edits)."""
    out = {}
    if os.path.exists(path):
        for line in open(path):
            line = line.rstrip("\r\n")
            if re.match(r"^(export\s+)?[A-Za-z_]\w*=", line):
                k, v = re.sub(r"^export\s+", "", line).split("=", 1)
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                    v = v[1:-1]
                out[k] = v
    return out


def cfg():
    c = read_env(CONFIG)
    c.setdefault("AGENT_NAME", "Pi")
    c.setdefault("MAIL_IN", "imap")
    c.setdefault("MAIL_OUT", "resend" if c["MAIL_IN"] == "resend" else "smtp")
    c.setdefault("WORKSPACE", os.path.join(HOME, "workspace"))
    for k, v in {"POLL": "30", "WORKERS": "2", "TURN_HOURS": "4", "MAX_AGE_HOURS": "72", "DKIM_REQUIRE_TO": "1",
                 "IMAP_PORT": "993", "IMAP_FOLDER": "INBOX", "SMTP_PORT": "465"}.items():
        c.setdefault(k, v)
    c.setdefault("SIGNATURE", "-- \nSent from my Pi")
    c["AGENT_ADDRESS"] = c.get("AGENT_ADDRESS", "").lower()
    return c


def allowed(c):
    return {a.lower() for a in ADDR_RE.findall(c.get("ALLOWED_SENDERS", ""))}


def agent_addresses(c):
    return {c["AGENT_ADDRESS"], *[a.lower() for a in ADDR_RE.findall(c.get("EXTRA_AGENT_ADDRESSES", ""))]} - {""}


def aliases(c):
    """MODEL_ALIASES="main=claude-bridge/claude-opus-5-5, grok=xai/grok-4.7" -> {"main": ..., "grok": ...}"""
    return dict(p.split("=", 1) for p in re.split(r"[,\s]+", c.get("MODEL_ALIASES", "")) if "=" in p)


def log(**rec):
    os.makedirs(LOGS, exist_ok=True)
    line = json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **rec}, ensure_ascii=False)
    with lock:
        with open(os.path.join(LOGS, time.strftime("%Y-%m") + ".jsonl"), "a") as f:
            f.write(line + "\n")
    print(line, flush=True)


# ---- state: seen Message-IDs, Message-ID -> session, running turns, mailbox cursor ----
def load_state():
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    st.setdefault("since", time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()))
    for k, v in {"seen": [], "msgids": [], "threads": {}, "running": {}, "last": {}, "models": {}}.items():
        st.setdefault(k, v)
    return st


def save_state(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    st["seen"], st["msgids"] = st["seen"][-2000:], st["msgids"][-5000:]
    tmp = STATE + ".tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(st, f)
    os.replace(tmp, STATE)


def merge_new_threads(st):
    """`bridge.py send` runs as its own process: it drops Message-ID -> session files here instead of writing state.json."""
    os.makedirs(NEW_THREADS, exist_ok=True)
    for name in os.listdir(NEW_THREADS):
        p = os.path.join(NEW_THREADS, name)
        try:
            st["threads"].update(json.load(open(p)))
            os.unlink(p)
        except (OSError, ValueError) as x:
            log(event="new_thread_error", file=name, error=str(x))


# ---- transports: inbound ----
def imap_connect(c):
    """IMAP_TLS: ssl (default for port 993), starttls (default otherwise) or none (tests, local servers)."""
    port = int(c["IMAP_PORT"])
    if c.get("IMAP_TLS", "ssl" if port == 993 else "starttls") == "ssl":
        m = imaplib.IMAP4_SSL(c["IMAP_HOST"], port, ssl_context=ssl.create_default_context(), timeout=60)
    else:
        m = imaplib.IMAP4(c["IMAP_HOST"], port, timeout=60)
        if c.get("IMAP_TLS", "starttls") != "none":
            m.starttls(ssl.create_default_context())
    m.login(c.get("IMAP_USER") or c["AGENT_ADDRESS"], c["IMAP_PASSWORD"])
    return m


def imap_fetch(c, st):
    """Yield (id, raw) for each new message (UID above the cursor). The first run starts at the current end of the
    mailbox: old mail is not processed. Messages are marked \\Seen after they are read."""
    m = imap_connect(c)
    try:
        folder = c["IMAP_FOLDER"]
        typ, data = m.status(folder, "(UIDVALIDITY UIDNEXT)")
        info = dict(re.findall(rb"(UIDVALIDITY|UIDNEXT) (\d+)", data[0]))
        validity, nxt = int(info[b"UIDVALIDITY"]), int(info[b"UIDNEXT"])
        cur = st.setdefault("imap", {})
        if cur.get("validity") != validity:
            cur.update(validity=validity, last=nxt - 1)
            log(event="imap_cursor", validity=validity, last=nxt - 1)
            return
        m.select(folder)
        typ, data = m.uid("search", None, f"UID {cur['last'] + 1}:*")
        for uid in sorted(int(u) for u in (data[0] or b"").split() if int(u) > cur["last"]):
            typ, d = m.uid("fetch", str(uid), "(BODY.PEEK[])")
            raw = next((p[1] for p in d if isinstance(p, tuple)), None)
            cur["last"] = uid
            if raw:
                m.uid("store", str(uid), "+FLAGS", "(\\Seen)")
                yield f"imap-{validity}-{uid}", raw
    finally:
        try:
            m.logout()
        except Exception:
            pass


def resend_api(c, path, body=None):
    req = urllib.request.Request(f"https://api.resend.com/{path}", method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {c['RESEND_API_KEY']}", "Content-Type": "application/json",
                                          "User-Agent": "sent-from-my-pi/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as x:
        raise RuntimeError(f"Resend {x.code}: {x.read()[:300]!r}")


def resend_fetch(c, st):
    """Yield (id, raw) for each mail that Resend received for the agent address since the first start."""
    for e in sorted(resend_api(c, "emails/receiving?limit=50").get("data", []), key=lambda x: x.get("created_at", "")):
        if e["id"] in st["seen"] or e.get("created_at", "")[:19].replace(" ", "T") < st["since"]:
            continue
        if not agent_addresses(c) & {a.lower() for a in (e.get("to") or []) + (e.get("cc") or [])}:
            continue
        url = (resend_api(c, f"emails/receiving/{e['id']}").get("raw") or {}).get("download_url")
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sent-from-my-pi/0.1"}), timeout=60).read()
        yield e["id"], raw


# ---- transports: outbound ----
def send_mail(c, to, subject, text, cc=(), reply_to_msgid=None, refs=(), files=(), auto=False):
    """Send one plain-text mail. Return its Message-ID (a reply to it maps back to the session)."""
    domain = c["AGENT_ADDRESS"].split("@")[-1]
    msgid = make_msgid(domain=domain)
    if c.get("SIGNATURE") and not auto:
        text = text.rstrip() + "\n\n" + c["SIGNATURE"].replace("\\n", "\n")
    headers = {"Message-ID": msgid}
    if reply_to_msgid:
        headers["In-Reply-To"] = reply_to_msgid
        headers["References"] = " ".join(dict.fromkeys(list(refs) + [reply_to_msgid]))
    if auto:
        headers["Auto-Submitted"] = "auto-replied"
    atts, size, notes = [], 0, ""
    for p in files:
        try:
            data = open(p, "rb").read()
        except OSError as x:
            notes += f"\n\n[attachment skipped: {p}: {x.strerror}]"
            continue
        size += len(data)
        if size > ATTACH_MAX:
            notes += f"\n\n[attachment skipped, over {ATTACH_MAX // 2**20} MB in total: {p}]"
            continue
        atts.append((os.path.basename(p), data))
    text += notes
    if os.environ.get("SFMP_DRY_SEND"):
        log(event="dry_send", to=list(to), cc=list(cc), subject=subject, chars=len(text), msgid=msgid, attachments=len(atts), text=text[:2000])
        return msgid
    if c["MAIL_OUT"] == "resend":
        # Resend makes its own Message-ID (a custom one is not documented). Replies still map to the session through
        # the References chain, which holds the sender's own Message-IDs; a reply to `send` mail opens a new session.
        body = {"from": formataddr((c["AGENT_NAME"], c["AGENT_ADDRESS"])), "to": list(to), "subject": subject, "text": text,
                "headers": {k: v for k, v in headers.items() if k != "Message-ID"}}
        if cc:
            body["cc"] = list(cc)
        if atts:
            body["attachments"] = [{"filename": n, "content": base64.b64encode(d).decode()} for n, d in atts]
        resend_api(c, "emails", body)
        return msgid
    m = EmailMessage()
    m["From"] = formataddr((c["AGENT_NAME"], c["AGENT_ADDRESS"]))
    m["To"] = ", ".join(to)
    if cc:
        m["Cc"] = ", ".join(cc)
    m["Subject"], m["Date"] = subject, formatdate(localtime=False)
    for k, v in headers.items():
        m[k] = v
    m.set_content(text)
    for n, d in atts:
        m.add_attachment(d, maintype="application", subtype="octet-stream", filename=n)
    s = smtp_connect(c)
    try:
        s.send_message(m)
    finally:
        s.quit()
    return msgid


def smtp_connect(c):
    """SMTP_TLS: ssl (default for port 465), starttls (default otherwise) or none (tests, local relays)."""
    port, ctx = int(c["SMTP_PORT"]), ssl.create_default_context()
    host = c.get("SMTP_HOST") or c.get("IMAP_HOST", "").replace("imap", "smtp", 1)
    mode = c.get("SMTP_TLS") or ("ssl" if port == 465 else "starttls")
    s = smtplib.SMTP_SSL(host, port, context=ctx, timeout=60) if mode == "ssl" else smtplib.SMTP(host, port, timeout=60)
    if mode == "starttls":
        s.starttls(context=ctx)
    s.login(c.get("SMTP_USER") or c.get("IMAP_USER") or c["AGENT_ADDRESS"], c.get("SMTP_PASSWORD") or c["IMAP_PASSWORD"])
    return s


def notify(c, text):
    """A service notice: to Telegram when TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set, else by mail to ADMIN."""
    try:
        if c.get("TELEGRAM_BOT_TOKEN") and c.get("TELEGRAM_CHAT_ID"):
            req = urllib.request.Request(f"https://api.telegram.org/bot{c['TELEGRAM_BOT_TOKEN']}/sendMessage", method="POST",
                                         data=json.dumps({"chat_id": c["TELEGRAM_CHAT_ID"], "text": text[:4000],
                                                          "disable_web_page_preview": True}).encode(),
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=30).read()
        elif c.get("ADMIN"):
            send_mail(c, [c["ADMIN"]], f"{c['AGENT_NAME']}: service notice", text, auto=True)
    except Exception as x:
        log(event="notify_failed", error=f"{type(x).__name__}: {x}")


# ---- trust check ----
def dkim_ok(c, raw, msg, sender):
    """(True, to_signed) if a valid DKIM signature with d=<From domain> covers From (and To/Cc when required)."""
    import dkim
    from dkim.util import parse_tag_value
    dom = sender.split("@")[1]
    pins = {d.strip().lower(): {s.strip().lower() for s in ss.split(",")}
            for d, ss in (p.split("=", 1) for p in c.get("DKIM_SELECTORS", "").split(";") if "=" in p)}
    dnsfunc = test_dns() if os.environ.get("SFMP_TEST_DKIM_DNS") else None
    for i, (k, sig) in enumerate((k, v) for k, v in msg.items() if k.lower() == "dkim-signature"):
        try:
            tags = parse_tag_value(re.sub(r"\s+", "", str(sig)).encode())
            d, sel = tags[b"d"].decode().lower(), tags[b"s"].decode().lower()
            h = {x.strip().lower() for x in tags[b"h"].decode().split(":")}
        except Exception:
            continue
        if d != dom or "from" not in h:
            continue
        if dom in pins and sel not in pins[dom]:
            log(event="dkim_selector_rejected", sender=sender, selector=sel)
            continue
        to_signed = bool({"to", "cc"} & h)
        if c["DKIM_REQUIRE_TO"] == "1" and not to_signed:
            continue
        try:
            ok = dkim.DKIM(raw).verify(idx=i, dnsfunc=dnsfunc) if dnsfunc else dkim.DKIM(raw).verify(idx=i)
            if ok:
                return True, to_signed
        except Exception as x:
            log(event="dkim_error", sender=sender, error=f"{type(x).__name__}: {x}")
    return False, False


def test_dns():
    """Tests only: SFMP_TEST_DKIM_DNS is a JSON file {"<selector>._domainkey.<domain>.": "v=DKIM1; k=rsa; p=..."}."""
    recs = json.load(open(os.environ["SFMP_TEST_DKIM_DNS"]))
    return lambda name, timeout=5: recs.get(name.decode() if isinstance(name, bytes) else name, "").encode()


def verify(c, raw, msg):
    """Return (sender, None) if the mail is from an allowed person and addressed to the agent, else (sender, reason)."""
    froms = getaddresses(msg.get_all("From", []))
    sender = froms[0][1].lower() if len(froms) == 1 else ""
    if sender in agent_addresses(c):
        return sender, "from the agent itself"
    auto = (msg.get("Auto-Submitted") or "no").strip().lower()
    if auto != "no" or (msg.get("Precedence") or "").strip().lower() in ("bulk", "junk", "list", "auto_reply"):
        return sender, "auto-reply or bulk mail"
    if sender not in allowed(c):
        return sender, "sender not in ALLOWED_SENDERS"
    rcpts = {a.lower() for _, a in getaddresses(msg.get_all("To", []) + msg.get_all("Cc", []))}
    if not rcpts & agent_addresses(c):
        return sender, "not addressed to the agent"
    try:
        age = time.time() - parsedate_to_datetime(msg["Date"]).timestamp()
    except Exception:
        return sender, "no Date"
    if age > int(c["MAX_AGE_HOURS"]) * 3600:
        return sender, f"Date is {int(age // 3600)} h old"
    ok, _ = dkim_ok(c, raw, msg, sender)
    if not ok:
        need = "From and To" if c["DKIM_REQUIRE_TO"] == "1" else "From"
        return sender, f"no valid DKIM signature with d={sender.split('@')[1]} over {need}"
    return sender, None


# ---- message parts ----
def body_text(msg, strip_quote):
    part = msg.get_body(preferencelist=("plain", "html"))
    t = part.get_content() if part else ""
    if part is not None and part.get_content_type() == "text/html":
        t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(style|script).*?</\1>", "", t)))
    if strip_quote:  # the session holds the earlier mail; drop the quote (keep forwarded mail: it is new)
        keep = []
        for line in t.splitlines():
            if line.startswith(">") or re.match(r"^(On .+ wrote:|.+ (пишет|написал[аи]?):|Le .+ a écrit ?:|Am .+ schrieb .+:|-{2,} ?Original Message|_{10,})", line.strip()):
                break
            keep.append(line)
        t = "\n".join(keep)
    return re.sub(r"\n{3,}", "\n\n", t.replace("\r", "")).strip()[:60000]


def save_attachments(msg, sid):
    out = []
    for part in msg.iter_attachments():
        name = re.sub(r"[^\w.\-]+", "_", part.get_filename() or "file")[:120]
        data = part.get_payload(decode=True) or b""
        d = os.path.join(INBOX, sid)
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, f"{time.strftime('%Y%m%dT%H%M%S')}-{name}")
        open(path, "wb").write(data)
        out.append(f"{path} ({len(data)} bytes)")
    return out


def thread_ids(msg):
    refs = re.findall(r"<[^>]+>", (msg.get("References") or "") + " " + (msg.get("In-Reply-To") or ""))
    return list(dict.fromkeys(refs)), (msg.get("Message-ID") or "").strip()


def reply(c, st, r, text, files=(), auto=False):
    subj = r["subject"] or "(no subject)"
    out = send_mail(c, [r["sender"]], subj if subj.lower().startswith("re:") else f"Re: {subj}", text,
                    reply_to_msgid=r["msgid"] or None, refs=r["refs"], files=files, auto=auto)
    with lock:
        st["threads"][out] = r["sid"]
        save_state(st)
    return out


# ---- one Pi turn ----
def run_pi(c, sid, prompt, model):
    if os.environ.get("SFMP_FAKE_PI"):  # tests: no model call
        return f"[fake Pi] session {sid[:8]}, model {model}, prompt {len(prompt)} chars:\n{prompt[:600]}", "", 0
    pi = c.get("PI") or shutil.which("pi") or os.path.join(HOME, ".local/bin/pi")
    prompt_file = os.path.join(CONF_DIR, "system-prompt.md")
    if not os.path.exists(prompt_file):
        prompt_file = os.path.join(HERE, "system-prompt.md")
    cmd = [pi, "-p", "--mode", "json", "--session-dir", SESSIONS, "--session-id", sid,
           "--append-system-prompt", open(prompt_file).read().replace("{AGENT_ADDRESS}", c["AGENT_ADDRESS"])]
    if model:
        cmd += ["--model", model]
    path = ":".join(p for p in [os.path.dirname(pi), c.get("EXTRA_PATH", ""), f"{HOME}/.local/bin", f"{HOME}/bin",
                                "/usr/local/bin", "/usr/bin", "/bin"] if p)
    # The agent shell gets agent.env (tool keys), not config.env (the mailbox password).
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("SFMP_")}, **read_env(AGENT_ENV), "PATH": path}
    os.makedirs(c["WORKSPACE"], exist_ok=True)
    p = subprocess.Popen(cmd + [prompt], cwd=c["WORKSPACE"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    limit = int(float(c["TURN_HOURS"]) * 3600)
    try:
        out, err = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        out, err = p.communicate()
        err += f"\ntimeout after {c['TURN_HOURS']} h"
    text, error, tools = "", "", 0
    for line in out.splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") == "tool_execution_start":
            tools += 1
        elif r.get("type") == "message_end" and (r.get("message") or {}).get("role") == "assistant":
            m = r["message"]
            t = "\n".join(x.get("text", "") for x in m.get("content") or [] if x.get("type") == "text").strip()
            if t:
                text = t
            error = (m.get("errorMessage") or "unknown error") if m.get("stopReason") == "error" else ""
    if p.returncode and not error:
        error = (err.strip().splitlines() or [f"exit {p.returncode}"])[-1]
    return text, error, tools


def turn(st, rid, r, prompt):
    """Run one Pi turn for a thread and send the report. `r` stays in st["running"] until the reply is out."""
    sid = r["sid"]
    with lock:
        lk = thread_locks.setdefault(sid, threading.Lock())
    with lk:
        with lock:
            st["running"][rid] = r
            save_state(st)
        c = cfg()
        model = aliases(c).get(st["models"].get(sid, ""), "") or c.get("MODEL", "")
        t0 = time.time()
        out, error, tools = run_pi(c, sid, prompt, model)
        if error and LIMIT_RE.search(error) and c.get("FALLBACK_MODEL"):
            log(event="fallback", session=sid, error=error, to=c["FALLBACK_MODEL"])
            out, error, t2 = run_pi(c, sid, "The last turn stopped on a usage limit. Continue the task from the email above and finish it.",
                                    c["FALLBACK_MODEL"])
            tools += t2
        mins = round((time.time() - t0) / 60, 1)
        attach = re.findall(r"^ATTACH:\s*(\S.*?)\s*$", out, re.M)
        report = re.sub(r"^ATTACH:.*\n?", "", out, flags=re.M).strip()
        if error:
            report = (report + "\n\n" if report else "") + (f"The turn stopped with an error: {error}\n"
                      "Reply to this email to continue in the same session.")
        reply(c, st, r, report or "The agent finished with no text. Reply to this email to ask for the report.",
              [p for p in attach if os.path.realpath(p).startswith((HOME + "/", "/tmp/"))])
        with lock:
            st["running"].pop(rid, None)
            save_state(st)
    log(event="replied", session=sid, minutes=mins, tools=tools, error=error, chars=len(report), attachments=len(attach))
    if error:
        notify(c, f"Turn error in \"{r['subject']}\" ({r['sender']}), session {sid}: {error[:500]}")


# ---- one inbound mail ----
def handle(rid, raw, st):
    c = cfg()
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    sender, reason = verify(c, raw, msg)
    subject = str(msg.get("Subject") or "")
    refs, msgid = thread_ids(msg)
    with lock:
        replay = bool(msgid) and msgid in st["msgids"]
        if msgid and not replay:
            st["msgids"].append(msgid)
            save_state(st)
    if replay:
        reason = "Message-ID seen before"
    if reason:
        log(event="dropped", id=rid, reason=reason, sender=sender, subject=subject)
        if sender in allowed(c) and reason not in ("auto-reply or bulk mail",):
            notify(c, f"Dropped mail \"{subject}\" from {sender}: {reason}")
        return
    with lock:
        sid = next((st["threads"][x] for x in reversed(refs) if x in st["threads"]), None)
        known = sid is not None and any(sid in f for f in (os.listdir(SESSIONS) if os.path.isdir(SESSIONS) else []))
        sid = sid or str(uuid.uuid4())
        st["threads"][msgid] = sid
        save_state(st)
    # a reply to the agent's own first mail (bridge.py send) has no session yet: keep the quote, it is the context
    text = body_text(msg, bool(refs) and known)
    m = re.match(r"\s*/([\w.-]+)\b", text)
    if m and m.group(1) in aliases(c):
        text = text[m.end():].lstrip(" .:,-")
        with lock:
            st["models"][sid] = m.group(1)
            save_state(st)
    files = save_attachments(msg, sid)
    r = {"sid": sid, "sender": sender, "subject": subject, "msgid": msgid, "refs": refs}
    ru = bool(re.search(r"[а-яё]", text.lower()))
    reply(c, st, r, (f"Принято. Работаю над задачей и пришлю полный отчёт в эту ветку.\nСессия {sid[:8]}." if ru else
                     f"Accepted. I work on the task now and will send the full report to this thread.\nSession {sid[:8]}.")
          + ("" if not known else (" Контекст ветки загружен." if ru else " The earlier mail of this thread is in the session.")),
          auto=True)
    prompt = (f"Email from {sender}\nSubject: {subject}\nDate: {msg.get('Date')}\n"
              + ("Attachments saved:\n" + "\n".join(files) + "\n" if files else "") + f"\n{text}")
    log(event="request", sender=sender, subject=subject, session=sid, new=not known, text=text[:300], files=len(files),
        model=st["models"].get(sid, "default"))
    with lock:
        st["last"][sid] = r
    turn(st, rid, r, prompt)


def injected(st):
    """Yield (rid, thread, prompt) for each file in INJECT; each file is removed before its turn starts."""
    os.makedirs(INJECT, mode=0o700, exist_ok=True)
    for name in sorted(os.listdir(INJECT)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(INJECT, name)
        try:
            j = json.load(open(path))
            os.unlink(path)
            sids = {s for s in st["threads"].values() if s.startswith(j["session"])}
            if len(sids) != 1:
                raise ValueError(f"session {j['session']!r} matches {len(sids)} threads")
            sid = sids.pop()
            r = st["last"].get(sid)
            if not r:
                raise ValueError(f"no reply data for session {sid[:8]}")
        except Exception as x:
            log(event="inject_error", file=name, error=f"{type(x).__name__}: {x}")
            continue
        log(event="inject", session=sid, file=name, text=j["text"][:300])
        yield f"inject-{name}", r, f"Message from the owner, typed in a shell on this server (not an email):\n\n{j['text']}"


def main():
    st = load_state()
    c = cfg()
    log(event="start", mailbox=c["AGENT_ADDRESS"], mail_in=c["MAIL_IN"], mail_out=c["MAIL_OUT"], resume=len(st["running"]))
    pool = concurrent.futures.ThreadPoolExecutor(int(c["WORKERS"]))

    def guarded(fn, label, *a):
        def run():
            try:
                fn(*a)
            except Exception as x:  # one bad mail must not stop the service
                log(event="error", id=label, error=f"{type(x).__name__}: {x}")
                notify(cfg(), f"sent-from-my-pi error on {label}: {type(x).__name__}: {x}")
        pool.submit(run)

    for rid, r in list(st["running"].items()):
        log(event="resume", session=r["sid"], subject=r["subject"])
        guarded(turn, rid, st, rid, r, RESUME)
    if st["running"]:
        notify(c, f"sent-from-my-pi restarted; it continues {len(st['running'])} stopped turns: "
               + "; ".join(r["subject"] for r in st["running"].values()))

    fetch = {"imap": imap_fetch, "resend": resend_fetch}
    fails = 0
    while True:
        c = cfg()
        with lock:
            merge_new_threads(st)
        for rid, r, prompt in injected(st):
            guarded(turn, rid, st, rid, r, prompt)
        try:
            for rid, raw in fetch[c["MAIL_IN"]](c, st):
                with lock:
                    if rid in st["seen"]:
                        continue
                    st["seen"].append(rid)  # mark first: a crash must not run a task twice
                    save_state(st)
                guarded(handle, rid, rid, raw, st)
            with lock:
                save_state(st)
            fails = 0
        except Exception as x:
            fails += 1
            log(event="poll_error", error=f"{type(x).__name__}: {x}")
            if fails == max(1, 1800 // int(c["POLL"])):
                notify(c, f"sent-from-my-pi cannot read the mailbox for 30 min: {type(x).__name__}: {x}")
        time.sleep(int(c["POLL"]))


# ---- CLI ----
def cli_send(argv):
    ap = argparse.ArgumentParser(prog="bridge.py send")
    ap.add_argument("--to", action="append", required=True)
    ap.add_argument("--cc", action="append", default=[])
    ap.add_argument("--subject", required=True)
    ap.add_argument("--body-file", required=True)
    ap.add_argument("--attach", action="append", default=[])
    a = ap.parse_args(argv)
    c = cfg()
    bad = [x for x in a.to + a.cc if x.lower() not in allowed(c)]
    if bad:
        sys.exit(f"not in ALLOWED_SENDERS: {', '.join(bad)}. The agent starts new mail to allowed people only.")
    msgid = send_mail(c, a.to, a.subject, open(a.body_file).read(), cc=a.cc, files=a.attach)
    os.makedirs(NEW_THREADS, exist_ok=True)
    json.dump({msgid: str(uuid.uuid4())}, open(os.path.join(NEW_THREADS, f"{uuid.uuid4()}.json"), "w"))
    log(event="sent", to=a.to, cc=a.cc, subject=a.subject, msgid=msgid)
    print(f"sent {msgid}")


def cli_inject(argv):
    if len(argv) != 2:
        sys.exit("usage: bridge.py inject SESSION_ID_OR_PREFIX TEXT")
    os.makedirs(INJECT, mode=0o700, exist_ok=True)
    p = os.path.join(INJECT, f"{time.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}.json")
    json.dump({"session": argv[0], "text": argv[1]}, open(p, "w"))
    print(f"queued {p}; the service picks it up within one poll")


def cli_check(argv):
    c, ok = cfg(), True

    def line(good, what):
        nonlocal ok
        ok = ok and good
        print(f"{'ok  ' if good else 'FAIL'} {what}")

    line(os.path.exists(CONFIG), f"config {CONFIG}")
    if os.path.exists(CONFIG):
        line(oct(os.stat(CONFIG).st_mode & 0o777) == "0o600", "config mode is 600")
    line(bool(c["AGENT_ADDRESS"]), f"AGENT_ADDRESS = {c['AGENT_ADDRESS'] or '(empty)'}")
    line(bool(allowed(c)), f"ALLOWED_SENDERS = {', '.join(sorted(allowed(c))) or '(empty)'}")
    try:
        import dkim  # noqa: F401
        line(True, "dkimpy is installed")
    except ImportError:
        line(False, "dkimpy is installed (pip install dkimpy dnspython)")
    try:
        if c["MAIL_IN"] == "imap":
            m = imap_connect(c)
            typ, data = m.status(c["IMAP_FOLDER"], "(MESSAGES UIDNEXT)")
            m.logout()
            line(True, f"IMAP login {c.get('IMAP_HOST')}: {data[0].decode(errors='replace')}")
        else:
            n = len(resend_api(c, "emails/receiving?limit=1").get("data", []))
            line(True, f"Resend inbound API answers ({n} mail listed)")
    except Exception as x:
        line(False, f"inbound {c['MAIL_IN']}: {type(x).__name__}: {x}")
    try:
        if c["MAIL_OUT"] == "smtp":
            smtp_connect(c).quit()
            line(True, f"SMTP login {c.get('SMTP_HOST') or c.get('IMAP_HOST', '').replace('imap', 'smtp', 1)}:{c['SMTP_PORT']}")
        else:
            line(bool(c.get("RESEND_API_KEY")), "RESEND_API_KEY is set (outbound is not tested without a send)")
    except Exception as x:
        line(False, f"outbound {c['MAIL_OUT']}: {type(x).__name__}: {x}")
    pi = c.get("PI") or shutil.which("pi") or os.path.join(HOME, ".local/bin/pi")
    line(os.path.exists(pi), f"pi at {pi}")
    for name, model in [("MODEL", c.get("MODEL")), ("FALLBACK_MODEL", c.get("FALLBACK_MODEL"))] + sorted(aliases(c).items()):
        if not model:
            continue
        env = {**os.environ, **read_env(AGENT_ENV)}
        # claude-bridge (pi-claude-agent-sdk) runs on Pi's "anthropic" login; `auth check --model` cannot see that
        what = ["--provider", "anthropic"] if model.startswith("claude-bridge/") else ["--model", model]
        r = subprocess.run([pi, "auth", "check", *what], env=env, capture_output=True, text=True, timeout=120)
        line(r.returncode == 0, f"{name} {model}: {(r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr).strip() else r.returncode}")
    if "--turn" in argv:
        text, error, _ = run_pi(c, str(uuid.uuid4()), "Reply with one line: the model name you run on, and the word OK.", c.get("MODEL"))
        line(not error and "OK" in text, f"test turn: {error or text[:200]}")
    sys.exit(0 if ok else 1)


def cli_notify(argv):
    notify(cfg(), " ".join(argv))


if __name__ == "__main__":
    cmds = {"send": cli_send, "inject": cli_inject, "check": cli_check, "notify": cli_notify}
    if sys.argv[1:2] and sys.argv[1] in cmds:
        cmds[sys.argv[1]](sys.argv[2:])
    else:
        main()
