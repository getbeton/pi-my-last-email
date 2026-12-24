#!/usr/bin/env python3
"""pi-my-last-email bridge: a full Pi agent that you talk to by email. One email thread = one Pi session.

Flow for each new mail in the agent's mailbox (poll every POLL seconds):
1. Trust check on the raw message (the agent has a shell, so this is strict):
   - one From address, listed in ALLOWED_SENDERS;
   - a valid DKIM signature with d= equal to the From domain that covers From (and To/Cc if DKIM_REQUIRE_TO=1);
     optional selector pinning per domain (DKIM_SELECTORS). Opt-in for a domain that does not sign (SPF_DOMAINS):
     an SPF pass that the receiving server (SPF_RECEIVER) wrote above its own Received header;
   - an agent address in To or Cc; Date not older than MAX_AGE_HOURS; Message-ID not seen before;
   - no auto-reply (Auto-Submitted, Precedence), not from the agent itself.
2. Commands on the first line, handled by the bridge (the model does not see them). When ADMINS is set, only those
   addresses may send commands or a model alias; the others are users (the prompt says which):
   /connect [provider] [api key]   sign in to a model provider through `pi auth login` (link and code by mail)
   /model [provider/id]            show or set the default model;   /models   list the models that are ready
3. Thread -> session: In-Reply-To / References map to a session; else a new session (uuid).
4. "Accepted" reply, then one Pi turn (`pi -p --mode json`). One turn at a time per thread, WORKERS threads at a time.
   A first line "/<alias>" (MODEL_ALIASES) selects the model for the thread. On a usage limit the turn goes on with
   FALLBACK_MODEL (or MODEL, when the thread already ran on FALLBACK_MODEL). After a restart the bridge continues
   each stopped turn in its session.
5. One reply with the agent's final message. Lines "ATTACH: /abs/path" in it become attachments.

Mail: MAIL_IN = imap | resend | postgres (a table that a webhook fills with raw MIME, for example SendGrid Inbound
Parse), MAIL_OUT = smtp | resend | sendgrid. Config: ~/.config/pi-my-last-email/config.env (KEY=value, mode 600,
read again for each mail). A value "!command" is the output of that shell command (for a secret manager).
The agent's own tool keys go to agent.env in the same folder; the bridge passes that file (not config.env) to the
agent shell.

CLI:  bridge.py                    run the service
      bridge.py send --to A [--cc B] --subject S --body-file F [--attach P]...
      bridge.py inject SESSION TEXT a local message into a thread (the report goes by mail in that thread)
      bridge.py check [--turn]     config, mailbox login, SMTP login, model credential (no mail is sent)
      bridge.py notify TEXT        a service notice
"""
import argparse, base64, concurrent.futures, email, email.policy, fcntl, html, imaplib, json, os, pty, re, select, shutil, signal, smtplib, ssl, struct, subprocess, sys, termios, threading, time, urllib.error, urllib.request, uuid
from email.message import EmailMessage
from email.utils import formataddr, formatdate, getaddresses, make_msgid, parsedate_to_datetime

VERSION = "0.2.4"
HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
CONF_DIR = os.environ.get("PMLE_CONFIG_DIR", os.path.join(HOME, ".config/pi-my-last-email"))
CONFIG, AGENT_ENV = os.path.join(CONF_DIR, "config.env"), os.path.join(CONF_DIR, "agent.env")
DATA = os.environ.get("PMLE_DATA_DIR", os.path.join(HOME, ".local/share/pi-my-last-email"))
STATE_DIR = os.environ.get("PMLE_STATE_DIR", os.path.join(HOME, ".local/state/pi-my-last-email"))
STATE, LOGS = os.path.join(STATE_DIR, "state.json"), os.path.join(STATE_DIR, "log")
INJECT, NEW_THREADS = os.path.join(STATE_DIR, "inject"), os.path.join(STATE_DIR, "new-threads")
RESUME = ("The agent service restarted during your work on the last email in this thread, so your last tool call may not have "
          "finished. Check the real state first (files, git, running processes, what was already sent, uploaded or deployed). "
          "Then continue the task from the last email and finish it with the full report. Do not repeat an outside action that is done.")
LIMIT_RE = re.compile(r"rate.?limit|usage limit|429|quota|overloaded|limit reached", re.I)
ADDR_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
ATTACH_MAX = 25 * 1024 * 1024
UA = f"pi-my-last-email/{VERSION}"

lock = threading.RLock()   # re-entrant: log() takes it too
thread_locks = {}
busy = [0]   # tasks in the worker pool (running + queued): the Accepted reply shows the queue position
_cmd_cache = {}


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


def resolve(v):
    """A value "!command" is the stdout of the command (cached 10 min): keys can stay in a vault file."""
    if not v.startswith("!"):
        return v
    t, out = _cmd_cache.get(v, (0, ""))
    if time.time() - t > 600:
        out = subprocess.run(v[1:], shell=True, capture_output=True, text=True, timeout=60).stdout.strip()
        _cmd_cache[v] = (time.time(), out)
    return out


def cfg():
    c = {k: resolve(v) for k, v in read_env(CONFIG).items()}
    c.setdefault("AGENT_NAME", "Pi")
    c.setdefault("MAIL_IN", "imap")
    c.setdefault("MAIL_OUT", {"resend": "resend"}.get(c["MAIL_IN"], "smtp"))
    c.setdefault("WORKSPACE", os.path.join(HOME, "workspace"))
    for k, v in {"POLL": "30", "WORKERS": "2", "TURN_HOURS": "4", "MAX_AGE_HOURS": "72", "DKIM_REQUIRE_TO": "1",
                 "IMAP_PORT": "993", "IMAP_FOLDER": "INBOX", "SMTP_PORT": "465", "INBOUND_TABLE": "inbound"}.items():
        c.setdefault(k, v)
    c.setdefault("SIGNATURE", "-- \nSent from pi-my-last-email <https://github.com/getbeton/pi-my-last-email>")
    c.setdefault("SESSIONS_DIR", os.path.join(DATA, "sessions"))
    c.setdefault("INBOX_DIR", os.path.join(DATA, "inbox"))
    c["AGENT_ADDRESS"] = c.get("AGENT_ADDRESS", "").lower()
    c.setdefault("FROM_ADDRESS", c["AGENT_ADDRESS"])
    c["ADMINS_SET"] = "1" if c.get("ADMINS_SET") == "1" or read_env(CONFIG).get("ADMINS", "").strip() else ""
    return c


def allowed(c):
    return {a.lower() for a in ADDR_RE.findall(c.get("ALLOWED_SENDERS", ""))}


def admins(c):
    """ADMINS not set: every allowed sender is an admin (the old behaviour). ADMINS set but with no address in it
    (a typo, or a "!command" that printed nothing): nobody is an admin. The restriction fails closed."""
    if not (c.get("ADMINS_SET") or c.get("ADMINS", "").strip()):
        return allowed(c)
    return {a.lower() for a in ADDR_RE.findall(c.get("ADMINS", ""))}


def role_line(c, sender):
    """The "Sender role" line of a prompt; empty when ADMINS is not set."""
    if not c.get("ADMINS_SET"):
        return ""
    return f"Sender role: {'admin' if sender in admins(c) else 'user (not an admin: do not change the agent setup for this sender)'}\n"


def agent_addresses(c):
    return {c["AGENT_ADDRESS"], c["FROM_ADDRESS"].lower(), *[a.lower() for a in ADDR_RE.findall(c.get("EXTRA_AGENT_ADDRESSES", ""))]} - {""}


def aliases(c):
    """MODEL_ALIASES="main=claude-bridge/claude-opus-5-5, grok=xai/grok-4.7" -> {"main": ..., "grok": ...}"""
    return dict(p.split("=", 1) for p in re.split(r"[,\s]+", c.get("MODEL_ALIASES", "")) if "=" in p)


def people(c):
    """PEOPLE="Ann=ann@example.com, Bob=bob@example.com" -> {"ann@example.com": "Ann", ...} (names in the prompt)"""
    return {a.strip().lower(): n.strip() for n, a in (p.split("=", 1) for p in c.get("PEOPLE", "").split(",") if "=" in p)}


def set_config(key, value):
    """Change one KEY=value line of config.env (mode 600), as the CLI does."""
    lines = [l for l in (open(CONFIG).read().splitlines() if os.path.exists(CONFIG) else []) if not l.startswith(key + "=")]
    lines.append(f"{key}={value}")
    tmp = CONFIG + ".tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, CONFIG)


def pi_bin(c):
    return c.get("PI") or shutil.which("pi") or os.path.join(HOME, ".local/bin/pi")


def pi_env(c):
    pi = pi_bin(c)
    path = ":".join(p for p in [os.path.dirname(pi), c.get("EXTRA_PATH", ""), f"{HOME}/.local/bin", f"{HOME}/bin",
                                "/usr/local/bin", "/usr/bin", "/bin"] if p)
    # The agent shell gets agent.env (tool keys), not config.env (the mailbox password).
    keep = ("PMLE_CONFIG_DIR", "PMLE_DATA_DIR", "PMLE_STATE_DIR")   # `pi-my-last-email inject` from the agent finds this service
    return {**{k: v for k, v in os.environ.items() if not k.startswith("PMLE_") or k in keep}, **read_env(AGENT_ENV), "PATH": path}


def log(**rec):
    os.makedirs(LOGS, exist_ok=True)
    line = json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **rec}, ensure_ascii=False)
    with lock:
        with open(os.path.join(LOGS, time.strftime("%Y-%m") + ".jsonl"), "a") as f:
            f.write(line + "\n")
    print(line, flush=True)


# ---- state: seen ids, Message-ID -> session, running turns, mailbox cursor ----
def load_state():
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    st.setdefault("since", time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()))
    for k, v in {"seen": [], "msgids": [], "threads": {}, "running": {}, "last": {}, "models": {}, "replay": {}, "queued": {}, "senders": {}}.items():
        st.setdefault(k, v)
    for k in st.pop("msgids"):   # older state: a list; now Message-ID / signature -> time first seen
        st["replay"].setdefault(k, time.time())
    return st


def save_state(st):
    with lock:
        os.makedirs(STATE_DIR, exist_ok=True)
        st["seen"] = st["seen"][-2000:]
        # keep replay keys while the mail is fresh enough to pass the age check (+1 day); no count limit
        keep = time.time() - (int(read_env(CONFIG).get("MAX_AGE_HOURS") or 72) + 24) * 3600
        st["replay"] = {k: t for k, t in st.get("replay", {}).items() if t > keep}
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


# ---- inbound ----
def qfolder(name):
    """imaplib before 3.14 does not quote mailbox names: "[Gmail]/All Mail" needs quotes."""
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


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
        folder = qfolder(c["IMAP_FOLDER"])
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


def forget_mail(c, rid, msgid=""):
    """Delete one message that held a secret (an API key or a sign-in code) from the agent mailbox (IMAP only).
    Gmail keeps a deleted message in All Mail, so there the message goes to the Trash and is deleted there."""
    if not rid.startswith("imap-"):
        return
    try:
        _, validity, uid = rid.split("-")
        m = imap_connect(c)
        try:
            folder = qfolder(c["IMAP_FOLDER"])
            m.select(folder)
            if dict(re.findall(rb"(UIDVALIDITY) (\d+)", m.status(folder, "(UIDVALIDITY)")[1][0])).get(b"UIDVALIDITY") != validity.encode():
                return
            gmail = re.search(r"(^|\.)(gmail|googlemail)\.com$", c.get("IMAP_HOST", ""))
            if gmail:
                m.uid("copy", uid, qfolder("[Gmail]/Trash"))
            m.uid("store", uid, "+FLAGS", "(\\Deleted)")
            m.uid("expunge", uid) if b"UIDPLUS" in m.capabilities else m.expunge()
            if gmail and msgid:
                m.select(qfolder("[Gmail]/Trash"))
                for u in (m.uid("search", None, "HEADER", "Message-ID", msgid)[1][0] or b"").split():
                    m.uid("store", u, "+FLAGS", "(\\Deleted)")
                m.expunge()
            log(event="mail_deleted", id=rid)
        finally:
            m.logout()
    except Exception as x:
        log(event="mail_delete_failed", id=rid, error=f"{type(x).__name__}: {x}")


def resend_api(c, path, body=None):
    req = urllib.request.Request(f"https://api.resend.com/{path}", method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {c['RESEND_API_KEY']}", "Content-Type": "application/json", "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as x:
        raise RuntimeError(f"Resend {x.code}: {x.read()[:300]!r}")


def resend_fetch(c, st):
    """Yield (id, raw) for each mail that Resend received for an agent address since the first start."""
    for e in sorted(resend_api(c, "emails/receiving?limit=50").get("data", []), key=lambda x: x.get("created_at", "")):
        if e["id"] in st["seen"] or e.get("created_at", "")[:19].replace(" ", "T") < st["since"]:
            continue
        if not agent_addresses(c) & {a.lower() for a in (e.get("to") or []) + (e.get("cc") or [])}:
            continue
        try:
            url = (resend_api(c, f"emails/receiving/{e['id']}").get("raw") or {}).get("download_url")
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
        except Exception as x:   # one bad mail must not block the others; give up on it after 5 polls
            n = st.setdefault("fails", {}).get(e["id"], 0) + 1
            st["fails"][e["id"]] = n
            log(event="fetch_error", id=e["id"], tries=n, error=f"{type(x).__name__}: {x}")
            if n >= 5:
                st["seen"].append(e["id"])
            continue
        yield e["id"], raw


def pg_fetch(c, st):
    """Yield (id, raw) for each new row of INBOUND_TABLE (id, raw, processed_at, result) in INBOUND_DB_URL.
    A webhook fills the table (contrib/sendgrid-inbound-parse). The row is marked and its raw MIME cleared first:
    a crash must not run a task twice, and the raw mail can hold a key."""
    import psycopg
    t = re.sub(r"[^\w.]", "", c["INBOUND_TABLE"])
    with psycopg.connect(c["INBOUND_DB_URL"], autocommit=True, connect_timeout=30) as db:
        rows = db.execute(f"select id, raw from {t} where processed_at is null order by id limit 20").fetchall()
        for row_id, raw in rows:
            db.execute(f"update {t} set processed_at = now(), raw = null where id = %s", (row_id,))
            if raw:
                yield f"pg-{row_id}", raw.encode("utf-8", "surrogateescape") if isinstance(raw, str) else bytes(raw)


def pg_result(c, rid, result):
    if not rid.startswith("pg-"):
        return
    try:
        import psycopg
        t = re.sub(r"[^\w.]", "", c["INBOUND_TABLE"])
        with psycopg.connect(c["INBOUND_DB_URL"], autocommit=True, connect_timeout=30) as db:
            db.execute(f"update {t} set result = %s where id = %s", (result[:500], int(rid[3:])))
    except Exception as x:
        log(event="db_error", id=rid, error=f"{type(x).__name__}: {x}")


FETCH = {"imap": imap_fetch, "resend": resend_fetch, "postgres": pg_fetch}


# ---- outbound ----
def attach_roots(c):
    """Folders that an agent report may attach files from: HOME, /tmp, WORKSPACE and ATTACH_DIRS (comma-separated)."""
    dirs = [HOME, "/tmp", c["WORKSPACE"], *[d for d in re.split(r"[,\s]+", c.get("ATTACH_DIRS", "")) if d]]
    return tuple(os.path.realpath(os.path.expanduser(d)).rstrip("/") + "/" for d in dirs)


def read_attachment(p, roots=None):
    """Read a file; with roots, the file that is really open must lie under one of them. The path is checked on the
    open descriptor (/proc/self/fd), so a symlink swapped in after an earlier check cannot point outside."""
    with open(p, "rb") as f:
        if roots:
            fd = f"/proc/self/fd/{f.fileno()}"
            real = os.readlink(fd) if os.path.exists(fd) else os.path.realpath(p)
            if not real.startswith(roots):
                raise PermissionError(1, "outside the folders that the agent may attach from")
        return f.read()


def send_mail(c, to, subject, text, cc=(), reply_to_msgid=None, refs=(), files=(), auto=False, sign=None, roots=None):
    """Send one plain-text mail. Return its Message-ID (a reply to it maps back to the session).
    sign: add SIGNATURE (default: not for auto mail; the "Accepted" reply signs although it is auto)."""
    msgid = make_msgid(domain=c["FROM_ADDRESS"].split("@")[-1])
    if c.get("SIGNATURE") and (not auto if sign is None else sign):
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
            data = read_attachment(p, roots)
        except OSError as x:
            notes += f"\n\n[attachment skipped: {p}: {x.strerror}]"
            continue
        size += len(data)
        if size > ATTACH_MAX:
            notes += f"\n\n[attachment skipped, over {ATTACH_MAX // 2**20} MB in total: {p}]"
            continue
        atts.append((os.path.basename(p), data))
    text += notes
    sender = formataddr((c["AGENT_NAME"], c["FROM_ADDRESS"]))
    reply_to = c["AGENT_ADDRESS"] if c["AGENT_ADDRESS"] != c["FROM_ADDRESS"].lower() else ""
    if os.environ.get("PMLE_DRY_SEND"):
        log(event="dry_send", to=list(to), cc=list(cc), subject=subject, chars=len(text), msgid=msgid, attachments=len(atts), text=text[:2000])
        return msgid
    if c["MAIL_OUT"] == "resend":
        # Resend makes its own Message-ID (a custom one is not documented). Replies still map to the session through
        # the References chain, which holds the sender's own Message-IDs; a reply to `send` mail opens a new session.
        body = {"from": sender, "to": list(to), "subject": subject, "text": text,
                "headers": {k: v for k, v in headers.items() if k != "Message-ID"}}
        if cc:
            body["cc"] = list(cc)
        if reply_to:
            body["reply_to"] = reply_to
        if atts:
            body["attachments"] = [{"filename": n, "content": base64.b64encode(d).decode()} for n, d in atts]
        resend_api(c, "emails", body)
        return msgid
    if c["MAIL_OUT"] == "sendgrid":
        pers = {"to": [{"email": a} for a in to]}
        ccs = list(dict.fromkeys(a for a in cc if a.lower() not in {t.lower() for t in to}))
        if ccs:
            pers["cc"] = [{"email": a} for a in ccs]
        body = {"personalizations": [pers], "from": {"email": c["FROM_ADDRESS"], "name": c["AGENT_NAME"]},
                "subject": subject, "content": [{"type": "text/plain", "value": text}], "headers": headers,
                "tracking_settings": {"click_tracking": {"enable": False, "enable_text": False},
                                      "open_tracking": {"enable": False}, "subscription_tracking": {"enable": False}}}
        if reply_to:
            body["reply_to"] = {"email": reply_to, "name": c["AGENT_NAME"]}
        if atts:
            body["attachments"] = [{"filename": n, "content": base64.b64encode(d).decode()} for n, d in atts]
        req = urllib.request.Request("https://api.sendgrid.com/v3/mail/send", method="POST", data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {c['SENDGRID_API_KEY']}", "Content-Type": "application/json", "User-Agent": UA})
        try:
            urllib.request.urlopen(req, timeout=60).read()
        except urllib.error.HTTPError as x:
            raise RuntimeError(f"SendGrid {x.code}: {x.read()[:300]!r}")
        return msgid
    m = EmailMessage()
    m["From"], m["To"] = sender, ", ".join(to)
    if cc:
        m["Cc"] = ", ".join(cc)
    if reply_to:
        m["Reply-To"] = reply_to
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
    """Return the signed header names (a set) of the first valid DKIM signature with d=<From domain> that covers
    From, Date and Message-ID (and To or Cc when DKIM_REQUIRE_TO=1), and has no l= body length; else None."""
    import dkim
    from dkim.util import parse_tag_value
    dom = sender.split("@")[1]
    pins = {d.strip().lower(): {s.strip().lower() for s in ss.split(",")}
            for d, ss in (p.split("=", 1) for p in c.get("DKIM_SELECTORS", "").split(";") if "=" in p)}
    dnsfunc = test_dns() if os.environ.get("PMLE_TEST_DKIM_DNS") else None
    for i, sig in enumerate(v for k, v in msg.items() if k.lower() == "dkim-signature"):
        try:
            tags = parse_tag_value(re.sub(r"\s+", "", str(sig)).encode())
            d, sel = tags[b"d"].decode().lower(), tags[b"s"].decode().lower()
            h = {x.strip().lower() for x in tags[b"h"].decode().split(":")}
        except Exception:
            continue
        # l= lets a sender append unsigned text; Date and Message-ID must be signed (age and replay checks use them)
        if d != dom or not {"from", "date", "message-id"} <= h or b"l" in tags:
            continue
        if dom in pins and sel not in pins[dom]:
            log(event="dkim_selector_rejected", sender=sender, selector=sel)
            continue
        if c["DKIM_REQUIRE_TO"] == "1" and not {"to", "cc"} & h:
            continue
        try:
            if dkim.DKIM(raw).verify(idx=i, **({"dnsfunc": dnsfunc} if dnsfunc else {})):
                return h
        except Exception as x:
            log(event="dkim_error", sender=sender, error=f"{type(x).__name__}: {x}")
    return None


def test_dns():
    """Tests only: PMLE_TEST_DKIM_DNS is a JSON file {"<selector>._domainkey.<domain>.": "v=DKIM1; k=rsa; p=..."}."""
    recs = json.load(open(os.environ["PMLE_TEST_DKIM_DNS"]))
    return lambda name, timeout=5: recs.get(name.decode() if isinstance(name, bytes) else name, "").encode()


def spf_ok(c, msg, sender):
    """SPF_DOMAINS (opt-in, for a sender domain without DKIM): True when the receiving server SPF_RECEIVER wrote
    "Received-SPF: pass (<SPF_RECEIVER>: ...) ... envelope-from=<x@sender domain>" above its own top Received header.
    A sender can add headers only below the receiver's, so the check reads only the headers above the first Received."""
    dom, rcv = sender.split("@")[-1], c.get("SPF_RECEIVER", "").strip().lower()
    if not rcv or dom not in {d.lower() for d in re.split(r"[,\s]+", c.get("SPF_DOMAINS", "")) if d}:
        return False
    top = []
    for k, v in msg.items():
        if k.lower() == "received":
            if not re.search(r"\bby\s+" + re.escape(rcv) + r"\b", str(v), re.I):
                return False
            break
        top.append((k.lower(), re.sub(r"\s+", " ", str(v))))
    else:
        return False
    for k, v in top:
        m = re.search(r"envelope-from=<?[^@\s;>]+@([^\s;>]+)", v, re.I)
        if k == "received-spf" and re.match(r"\s*pass\s+\(" + re.escape(rcv) + ":", v, re.I) and m and m[1].lower() == dom:
            return True
    return False


ONE_ONLY = ("from", "to", "cc", "date", "message-id", "subject", "in-reply-to", "references")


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
    # DKIM signs only the last copy of a header: an extra unsigned To/Cc/Date on top could pass. One copy each.
    dup = [h for h in ONE_ONLY if len(msg.get_all(h, [])) > 1]
    if dup:
        return sender, f"more than one {dup[0]} header"
    try:
        age = time.time() - parsedate_to_datetime(msg["Date"]).timestamp()
    except Exception:
        return sender, "no Date"
    if age > int(c["MAX_AGE_HOURS"]) * 3600:
        return sender, f"Date is {int(age // 3600)} h old"
    signed = dkim_ok(c, raw, msg, sender)
    if signed is None and spf_ok(c, msg, sender):   # no signed headers: To/Cc are taken as they are
        log(event="spf_accept", sender=sender)
        signed = {"from", "date", "message-id", "to", "cc"}
    if signed is None:
        need = "From, Date, Message-ID and To" if c["DKIM_REQUIRE_TO"] == "1" else "From, Date and Message-ID"
        return sender, f"no valid DKIM signature with d={sender.split('@')[1]} over {need}"
    # the agent address must be in a signed To or Cc (or in any To/Cc when DKIM_REQUIRE_TO=0)
    heads = [h for h in ("To", "Cc") if c["DKIM_REQUIRE_TO"] != "1" or h.lower() in signed]
    if not {a.lower() for _, a in getaddresses(sum((msg.get_all(h, []) for h in heads), []))} & agent_addresses(c):
        return sender, "not addressed to the agent" + (" in a signed header" if c["DKIM_REQUIRE_TO"] == "1" else "")
    return sender, None


# ---- message parts ----
QUOTE_RE = re.compile(r"^(On .+ wrote:|.+ (пишет|написал[аи]?):|Le .+ a écrit ?:|Am .+ schrieb .+:|-{2,} ?Original Message|_{10,})")
FORWARD_RE = re.compile(r"^(-+ ?Forwarded message ?-+|Begin forwarded message:|-+ ?Пересылаемое сообщение ?-+)", re.I)


def body_text(msg, strip_quote):
    part = msg.get_body(preferencelist=("plain", "html"))
    t = part.get_content() if part else ""
    if part is not None and part.get_content_type() == "text/html":
        t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(style|script).*?</\1>", "", t)))
    subj = str(msg.get("Subject") or "").strip().lower()
    if strip_quote and not subj.startswith(("fw:", "fwd:")):  # the session holds the earlier mail; drop the quote
        lines, keep = t.splitlines(), []
        for i, line in enumerate(lines):
            s_ = line.strip()
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if FORWARD_RE.match(s_):   # forwarded mail is new text: keep it and the rest
                keep += lines[i:]
                break
            # Outlook quote header: "From: ..." then "Sent: ..." / "Date: ..." (a "From:" line alone stays)
            if line.startswith(">") or QUOTE_RE.match(s_) or (s_.startswith("From: ") and re.match(r"^(Sent|Date): ", nxt)):
                break
            keep.append(line)
        t = "\n".join(keep)
    # one argv string is limited to 128 KiB on Linux: cut by encoded bytes
    return re.sub(r"\n{3,}", "\n\n", t.replace("\r", "")).strip().encode()[:100000].decode(errors="ignore")


def attachment_parts(p):
    """Files of a mail. iter_attachments() skips parts inside multipart/alternative, where Apple Mail puts the file of a
    forwarded mail (alternative > [text/plain, mixed > [html, file, html]]). A message/* part is one attachment."""
    if p.get_content_maintype() == "message":
        yield p
    elif p.is_multipart():
        for s in p.iter_parts():
            yield from attachment_parts(s)
    elif p.get_content_disposition() == "attachment" or (p.get_filename() and p.get_content_disposition() != "inline") \
            or (p.get_content_disposition() == "inline" and p.get_filename() and p.get_content_maintype() != "text"):
        yield p


def save_attachments(c, msg, sid):
    out = []
    parts = [s for top in (msg.iter_parts() if msg.is_multipart() else []) for s in attachment_parts(top)]
    for i, part in enumerate(parts, 1):
        name = re.sub(r"[^\w.\-]+", "_", part.get_filename() or ("message.eml" if part.get_content_maintype() == "message" else "file"))[:120]
        data = part.get_payload(decode=True) if part.get_content_maintype() != "message" else part.get_content().as_bytes()
        data = data or b""
        d = os.path.join(c["INBOX_DIR"], sid)
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, f"{time.strftime('%Y%m%dT%H%M%S')}-{i}-{name}")
        open(path, "wb").write(data)
        out.append(f"{path} ({len(data)} bytes)")
    return out


def thread_ids(msg):
    refs = re.findall(r"<[^>]+>", (msg.get("References") or "") + " " + (msg.get("In-Reply-To") or ""))
    return list(dict.fromkeys(refs)), (msg.get("Message-ID") or "").strip()


def reply(c, st, r, text, files=(), auto=False, sign=None, roots=None):
    subj = r["subject"] or "(no subject)"
    for wait in (10, 60, 300, 0):   # a mail server that is down for a few minutes must not lose a report
        try:
            out = send_mail(c, [r["sender"]], subj if subj.lower().startswith("re:") else f"Re: {subj}", text,
                            reply_to_msgid=r["msgid"] or None, refs=r["refs"], files=files, auto=auto, sign=sign, roots=roots)
            break
        except Exception as x:
            if not wait:
                raise
            log(event="send_retry", session=r["sid"], error=f"{type(x).__name__}: {x}", wait=wait)
            time.sleep(wait)
    with lock:
        st["threads"][out] = r["sid"]
        save_state(st)
    return out


# ---- model logins by mail: /connect, /model, /models ----
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[()][0-9A-Za-z]|\r")
SECRET_RE = re.compile(r"(sk-[\w-]{12,}|sk-ant-[\w-]{12,}|gh[opsu]_\w{20,}|xai-[\w-]{20,}|AIza[\w-]{30,}|[A-Za-z0-9_\-]{48,})")
SUBSCRIPTIONS = {  # provider id -> what the person signs in with (pi auth login)
    "anthropic": "Claude Pro or Max (Anthropic sign-in)",
    "claude": "Claude Pro or Max through Claude Code (installs Claude Code + pi-claude-agent-sdk, then the Anthropic sign-in)",
    "openai-codex": "ChatGPT Plus or Pro, Codex models (device code)",
    "openai": "ChatGPT plan, OpenAI API models (sign-in link)",
    "github-copilot": "GitHub Copilot (device code)",
    "xai": "SuperGrok or X Premium (device code)",
    "google-ai-ultra": "Google AI Ultra (sign-in link)",
    "kimi-coding": "Kimi Code (device code)",
    "meta": "Meta Muse (device code)",
    "openrouter": "OpenRouter account (sign-in link)",
}
API_KEY_EXAMPLES = "anthropic, openai, google (Gemini), xai, openrouter, deepseek, mistral, groq, cerebras, together, fireworks, zai, moonshotai, minimax, huggingface, vercel-ai-gateway"
logins = {}    # sender -> Login that waits for the next mail of that sender in the same thread (a code or a redirect URL)
devices = {}   # sender -> device-code Login that Pi finishes by itself (kept only so that a new /connect can stop it)


class Login:
    """One `pi auth login <provider> --no-browser [--api-key]` in a pseudo-terminal. Pi prints a link and a device code,
    or a link and a prompt for the code / redirect URL, or a prompt for an API key. The bridge mails the text and types
    the person's answer. The credential goes to Pi's auth.json on this server; it never goes to the model."""

    def __init__(self, c, provider, api_key=False):
        self.provider, self.t0 = provider, time.time()
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 4000, 0, 0))
        env = {**pi_env(c), "TERM": "dumb", "BROWSER": "/bin/true", "NO_COLOR": "1"}
        cmd = [pi_bin(c), "auth", "login", provider] + (["--api-key"] if api_key else ["--no-browser"])
        self.p = subprocess.Popen(cmd, stdin=slave, stdout=slave, stderr=slave, env=env, cwd=HOME, start_new_session=True, close_fds=True)
        os.close(slave)
        self.fd, self.buf, self.pos = master, "", 0

    def read(self, secs, quiet=2.0):
        """Read until the process ends, or the output is quiet for `quiet` s after some output, or `secs` pass."""
        end, last = time.time() + secs, None
        while time.time() < end:
            if select.select([self.fd], [], [], 0.3)[0]:
                try:
                    chunk = os.read(self.fd, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                self.buf += ANSI_RE.sub("", chunk.decode(errors="replace"))
                last = time.time()
            elif self.p.poll() is not None:
                break
            elif last and time.time() - last > quiet:
                break
        new, self.pos = self.buf[self.pos:], len(self.buf)
        return new

    def send(self, line):
        os.write(self.fd, line.encode() + b"\r")

    def wait(self, secs):
        try:
            return self.p.wait(timeout=secs)
        except subprocess.TimeoutExpired:
            return None

    def close(self):
        if getattr(self, "closed", False):   # close once: a second os.close could hit a reused fd number
            return
        self.closed = True
        try:
            os.killpg(self.p.pid, signal.SIGKILL)
        except OSError:
            pass
        self.p.wait()
        try:
            os.close(self.fd)
        except OSError:
            pass


KEY_RE = re.compile(r"(sk-[\w-]{12,}|gh[opsu]_\w{20,}|xai-[\w-]{20,}|AIza[\w-]{30,})")


def clean(text, strict=True):
    """Pi output for a mail. strict: hide every long token (error text); else only key shapes (a sign-in link stays whole)."""
    return (SECRET_RE if strict else KEY_RE).sub("[hidden]", re.sub(r"[ \t]+\n", "\n", text)).strip()


def provider_ready(c, provider):
    r = subprocess.run([pi_bin(c), "auth", "check", "--provider", provider], env=pi_env(c), capture_output=True, text=True, timeout=120)
    return r.returncode == 0


def model_ready(c, model):
    """A model is ready when `pi --list-models` lists it (Pi lists only models with a login; this also covers
    providers from extensions, which `pi auth check --model` cannot resolve). claude-bridge also needs Pi's
    Anthropic login, which it uses to start Claude Code."""
    if model.startswith("claude-bridge/") and not provider_ready(c, "anthropic"):
        return False, ["no Anthropic login (send /connect claude)"]
    ok = model in ready_models(c, model.split("/")[0])
    return ok, ["ready" if ok else "not listed by pi --list-models: no login, or no such model"]


def ready_models(c, search=""):
    r = subprocess.run([pi_bin(c), "--list-models"] + ([search] if search else []), env=pi_env(c), capture_output=True, text=True, timeout=120)
    out = []
    for line in r.stdout.splitlines():
        p = line.split()
        if len(p) >= 2 and p[0] not in ("provider", "No") and re.match(r"^[\w.-]+$", p[0]):
            out.append(f"{p[0]}/{p[1]}")
    return out


def setup_claude_code(c):
    """`/connect claude`: Claude Code + the Pi package pi-claude-agent-sdk (provider claude-bridge), then Anthropic."""
    env = pi_env(c)
    if not shutil.which("claude", path=env["PATH"]):
        subprocess.run(["npm", "install", "-g", "--prefix", os.path.join(HOME, ".local"), "--silent", "@anthropic-ai/claude-code"],
                       env=env, capture_output=True, text=True, timeout=600, check=True)
    if "pi-claude-agent-sdk" not in subprocess.run([pi_bin(c), "list"], env=env, capture_output=True, text=True, timeout=120).stdout:
        subprocess.run([pi_bin(c), "install", "npm:pi-claude-agent-sdk"], env=env, capture_output=True, text=True, timeout=600, check=True)
    f = os.path.join(HOME, ".pi/agent/claude-bridge.json")
    j = json.load(open(f)) if os.path.exists(f) else {}
    j["pathToClaudeCodeExecutable"] = shutil.which("claude", path=env["PATH"])
    j.setdefault("provider", {}).setdefault("strictMcpConfig", True)
    json.dump(j, open(f, "w"), indent=2)


def connected(c, st, r, provider, output=""):
    """The login ended. Check it, then mail the result with the models that are now ready."""
    if provider_ready(c, "anthropic" if provider == "claude" else provider):
        models = ready_models(c, "claude-bridge" if provider == "claude" else provider)
        if provider == "claude":
            models = [m for m in models if m.startswith("claude-bridge/")] or models
        cur = c.get("MODEL", "")
        tip = (f"The default model is {cur}." if cur else "There is no default model yet.")
        reply(c, st, r, f"Connected: {provider}. Pi stored the login on the server.\n\n{tip} To make one of these the default, "
              f"reply with a first line /model <provider/model>:\n" + "\n".join(models[:40] or ["(Pi lists no model for this provider)"]), auto=True)
        notify(c, f"{r['sender']} connected the model provider {provider}.")
        log(event="connected", sender=r["sender"], provider=provider)
    else:
        reply(c, st, r, f"The sign-in to {provider} did not finish. Send /connect {provider} for a new link."
              + (f"\n\nPi said:\n{clean(output)[-800:]}" if output.strip() else ""), auto=True)
        log(event="connect_failed", sender=r["sender"], provider=provider)


def watch_device_login(c, st, r, lg):
    """A device-code login ends by itself after the person approves on the provider's site (15 min limit)."""
    code = lg.wait(15 * 60)
    if getattr(lg, "cancelled", False):   # a newer /connect of the same sender replaced this login
        return
    lg.read(2)
    with lock:
        if devices.get(r["sender"]) is lg:
            devices.pop(r["sender"], None)
    lg.close()
    if code is None:
        reply(c, st, r, f"The sign-in link for {lg.provider} expired after 15 minutes. Send /connect {lg.provider} for a new one.", auto=True)
    else:
        connected(c, st, r, lg.provider)


def command(c, st, rid, r, text):
    """Handle /connect, /model, /models. Return True when the mail was a command."""
    words = text.split()
    cmd = words[0].lower() if words else ""
    if cmd == "/models":
        ms = ready_models(c)
        reply(c, st, r, f"Models with a login on this server ({len(ms)}):\n" + "\n".join(ms[:120]) +
              f"\n\nDefault: {c.get('MODEL') or '(none)'}. Fallback: {c.get('FALLBACK_MODEL') or '(none)'}.", auto=True)
        return True
    if cmd == "/model":
        if len(words) < 2:
            reply(c, st, r, f"Default model: {c.get('MODEL') or '(none)'}. Fallback: {c.get('FALLBACK_MODEL') or '(none)'}.\n"
                  "To change it: /model <provider/model>. To see the models: /models.", auto=True)
            return True
        ok, why = model_ready(c, words[1])
        if ok:
            set_config("MODEL", words[1])
            log(event="model_set", sender=r["sender"], model=words[1])
        reply(c, st, r, f"Default model is now {words[1]}." if ok else
              f"{words[1]} is not ready ({why[0]}). Send /connect <provider> first, or /models for the list.", auto=True)
        return True
    if cmd != "/connect":
        return False
    if len(words) < 2:
        reply(c, st, r, "Connect a model provider. Reply with one line:\n\n"
              "Subscription sign-in (I mail you a link and a code):\n"
              + "\n".join(f"  /connect {k}   {v}" for k, v in SUBSCRIPTIONS.items())
              + f"\n\nAPI key: /connect <provider> <key>. Providers: {API_KEY_EXAMPLES} and the others in Pi's docs/providers.md. "
              "I delete a mail with a key from the agent mailbox (IMAP) after I read it; delete it from your Sent folder too.\n\n"
              "Use your own subscription for your own agent only. Most plans do not permit other people on your login.", auto=True)
        return True
    provider, key = words[1].lower(), (words[2] if len(words) > 2 else "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,40}", provider):
        reply(c, st, r, "That is not a provider id. Send /connect for the list.", auto=True)
        return True
    with lock:
        olds = (logins.pop(r["sender"], None), devices.pop(r["sender"], None))
    for old in olds:
        if old:
            old.cancelled = True
            old.close()
    if key:
        forget_mail(c, rid, r["msgid"])
    if provider == "claude":
        try:
            setup_claude_code(c)
        except Exception as x:
            reply(c, st, r, f"I could not install Claude Code here: {type(x).__name__}: {str(x)[:300]}", auto=True)
            return True
    lg = Login(c, "anthropic" if provider == "claude" else provider, api_key=bool(key))
    lg.provider = provider
    out = lg.read(40)
    if re.search(r"Enterprise URL|enterprise domain", out, re.I):   # GitHub Copilot: blank = github.com
        lg.send("")
        out += lg.read(40)
    if key and re.search(r"API key", out, re.I):
        lg.send(key)
        out = lg.read(60, quiet=5).replace(key, "[your key]")
    if lg.p.poll() is not None or (key and lg.wait(30) is not None):
        out += lg.read(2)
        lg.close()
        connected(c, st, r, provider, out)
        return True
    if key:
        lg.close()
        reply(c, st, r, f"Pi did not take the key for {provider}:\n\n{clean(out)[-800:]}", auto=True)
        return True
    shown = clean(out, strict=False)
    lg.sid = r["sid"]
    if re.search(r"Waiting for (authentication|authorization)", out, re.I):   # device code: Pi polls by itself
        with lock:
            devices[r["sender"]] = lg
        reply(c, st, r, f"Sign in to {provider} (the link works for 15 minutes):\n\n{shown}\n\n"
              "Open the link on any device, enter the code and approve. I write to this thread when Pi gets the login.", auto=True)
        threading.Thread(target=watch_device_login, args=(c, st, r, lg), daemon=True).start()
    elif re.search(r"paste|enter .*(code|key)|redirect URL", out, re.I):
        with lock:
            logins[r["sender"]] = lg
        what = "the API key" if re.search(r"API key", out, re.I) else "the code or the full address from the browser's address bar"
        reply(c, st, r, f"Sign in to {provider} (the link works for 15 minutes):\n\n{shown}\n\n"
              f"Open the link in any browser and approve. Then reply to this mail with {what} alone on the first line. "
              "I delete your reply from the agent mailbox after I read it.", auto=True)
    else:
        lg.close()
        reply(c, st, r, f"Pi did not start a sign-in for {provider}. Its output:\n\n{shown[-1500:] or '(nothing)'}\n\nSend /connect for the list.", auto=True)
    log(event="connect_started", sender=r["sender"], provider=provider)
    return True


def login_answer(c, st, rid, r, text):
    """The next mail of a sender with a waiting login: its first line goes into Pi's prompt."""
    first = next((l.strip() for l in text.splitlines() if l.strip()), "")
    with lock:   # two mails of one sender in one poll: only one of them may take the waiting login
        lg = logins.get(r["sender"])
        if not lg or getattr(lg, "sid", None) != r["sid"] or lg.p.poll() is not None or not first or first.startswith("/") \
                or time.time() - lg.t0 > 15 * 60:
            return False
        logins.pop(r["sender"], None)
    forget_mail(c, rid, r["msgid"])
    lg.send(first)
    out = lg.read(60, quiet=5).replace(first, "[your reply]")
    code = lg.wait(60)
    lg.close()
    if code == 0:
        connected(c, st, r, lg.provider, out)
    else:
        reply(c, st, r, f"The sign-in to {lg.provider} did not work. Send /connect {lg.provider} for a new link.\n\nPi said:\n{clean(out)[-600:]}", auto=True)
        log(event="connect_failed", sender=r["sender"], provider=lg.provider)
    return True


# ---- one Pi turn ----
def run_pi(c, sid, prompt, model):
    if os.environ.get("PMLE_FAKE_PI"):  # tests: no model call
        return f"[fake Pi] session {sid[:8]}, model {model}, prompt {len(prompt)} chars:\n{prompt[:600]}", "", 0
    prompt_file = os.path.join(CONF_DIR, "system-prompt.md")
    if not os.path.exists(prompt_file):
        prompt_file = os.path.join(HERE, "system-prompt.md")
    cmd = [pi_bin(c), "-p", "--mode", "json", "--session-dir", c["SESSIONS_DIR"], "--session-id", sid,
           "--append-system-prompt", open(prompt_file).read().replace("{AGENT_ADDRESS}", c["AGENT_ADDRESS"])]
    if model:
        cmd += ["--model", model]
    os.makedirs(c["WORKSPACE"], exist_ok=True)
    p = subprocess.Popen(cmd + [prompt], cwd=c["WORKSPACE"], env={**pi_env(c), "MAIL_SESSION": sid}, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    limit = int(float(c["TURN_HOURS"]) * 3600)
    try:
        out, err = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            out, err = p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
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


def turn(st, rid, r, prompt, resume=False):
    """Run one Pi turn for a thread and send the report. `r` stays in st["running"] until the reply is out.
    resume: a restart stopped this entry; when it already has a report, only the reply goes out again."""
    r = dict(r) if resume else {k: v for k, v in r.items() if k not in ("report", "files")}
    sid = r["sid"]
    with lock:
        lk = thread_locks.setdefault(sid, threading.Lock())
    with lk:
        with lock:
            st["running"][rid] = r
            st["queued"].pop(rid, None)
            save_state(st)
        c = cfg()
        model = aliases(c).get(r.get("alias", st["models"].get(sid, "")), "") or c.get("MODEL", "")
        error, tools, mins = "", 0, 0.0
        if r.get("report") is None:
            t0 = time.time()
            out, error, tools = run_pi(c, sid, prompt, model)
            other = c.get("MODEL", "") if model == c.get("FALLBACK_MODEL") else c.get("FALLBACK_MODEL", "")
            if error and LIMIT_RE.search(error) and other and other != model:
                log(event="fallback", session=sid, error=error, to=other)
                out, error, t2 = run_pi(c, sid, "The last turn stopped on a usage limit. Continue the task from the email above and finish it.", other)
                tools += t2
            mins = round((time.time() - t0) / 60, 1)
            attach = re.findall(r"^ATTACH:\s*(\S.*?)\s*$", out, re.M)
            report = re.sub(r"^ATTACH:.*\n?", "", out, flags=re.M).strip()
            if error:
                report = (report + "\n\n" if report else "") + (f"The turn stopped with an error: {error}\n"
                          "Reply to this email to continue in the same session.")
            with lock:   # keep the report: after a restart the bridge sends it again instead of a new turn
                r["report"] = report or "The agent finished with no text. Reply to this email to ask for the report."
                r["files"] = [p for p in attach if os.path.realpath(p).startswith(attach_roots(c))]
                save_state(st)
        report, files = r["report"], r.get("files", [])
        reply(c, st, r, report, files, roots=attach_roots(c))
        with lock:
            st["running"].pop(rid, None)
            save_state(st)
    log(event="replied", session=sid, minutes=mins, tools=tools, error=error, chars=len(report), attachments=len(files))
    if error:
        notify(c, f"Turn error in \"{r['subject']}\" ({r['sender']}), session {sid}: {error[:500]}")
    elif c.get("NOTIFY_EACH") == "1":
        notify(c, f"\"{r['subject']}\" ({r['sender']}): replied, {mins} min, {tools} tools, {len(report)} chars, "
               f"{model or 'default'}. Session {sid[:8]}: pi --session-dir {c['SESSIONS_DIR']} --session {sid}")


# ---- one inbound mail ----
def handle(rid, raw, st):
    c = cfg()
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    sender, reason = verify(c, raw, msg)
    subject = str(msg.get("Subject") or "")
    refs, msgid = thread_ids(msg)
    sig = re.sub(r"\s+", "", str(msg.get("DKIM-Signature") or ""))
    mb = re.search(r"(?:^|;)b=([^;]{20,60})", sig)   # the signature value: a replay with a new Message-ID has the same b=
    if not reason:   # record only mail that passed the trust check: junk must not push real keys out
        with lock:
            keys = [k for k in (msgid, "b=" + mb[1] if mb else "") if k]
            if any(k in st["replay"] for k in keys):
                reason = "Message-ID seen before"
            else:
                st["replay"].update({k: time.time() for k in keys})
                save_state(st)
    if reason:
        log(event="dropped", id=rid, reason=reason, sender=sender, subject=subject)
        if sender in allowed(c) and reason != "auto-reply or bulk mail":
            with lock:   # one notice per sender per 15 min: forged mail must not use up the mail quota
                last = st.setdefault("noticed", {})
                due = time.time() - last.get(sender, 0) > 900
                if due:
                    last[sender] = time.time()
            if due:
                notify(c, f"Dropped mail \"{subject}\" from {sender}: {reason}")
        return f"dropped: {reason}"
    with lock:
        sid = next((st["threads"][x] for x in reversed(refs) if x in st["threads"]), None)
        known = sid is not None and os.path.isdir(c["SESSIONS_DIR"]) and any(sid in f for f in os.listdir(c["SESSIONS_DIR"]))
        sid = sid or str(uuid.uuid4())
        st["threads"][msgid] = sid
        save_state(st)
    # a reply to the agent's own first mail (bridge.py send) has no session yet: keep the quote, it is the context
    text = body_text(msg, bool(refs) and known)
    r = {"sid": sid, "sender": sender, "subject": subject, "msgid": msgid, "refs": refs}
    admin = sender in admins(c)
    if admin and (login_answer(c, st, rid, r, text) or (text.startswith("/") and command(c, st, rid, r, body_text(msg, True)))):
        log(event="command", sender=sender, subject=subject, command=text.split()[0][:30] if text.split() else "login answer")
        return "accepted: command"
    m = re.match(r"\s*/([\w.-]+)\b", text)
    if not admin and m and (m.group(1) in aliases(c) or m.group(1).lower() in ("connect", "model", "models")):
        reply(c, st, r, "Эту команду выполняет только администратор агента.\nOnly the agent's admin may send this command.", auto=True)
        log(event="command_denied", sender=sender, subject=subject, command=m.group(0).strip()[:30])
        return "accepted: command denied"
    if m and m.group(1) in aliases(c):
        text = text[m.end():].lstrip(" .:,-")
        with lock:
            st["models"][sid] = m.group(1)
            save_state(st)
    r["alias"] = st["models"].get(sid, "")   # this task keeps the model of its own mail, also when it waits in the queue
    if not (aliases(c).get(st["models"].get(sid, "")) or c.get("MODEL")):
        reply(c, st, r, "The agent has no model yet. Send me a mail with one line: /connect", auto=True)
        log(event="no_model", sender=sender, subject=subject)
        return "accepted: no model"
    files = save_attachments(c, msg, sid)
    ru = bool(re.search(r"[а-яё]", text.lower()))
    n, wait = int(c["WORKERS"]), busy[0] - int(c["WORKERS"])   # wait: tasks already in the queue
    queue = ("" if wait < 0 else f"\nВсе {n} воркера заняты, в очереди перед этой задачей: {wait}. Начну, когда освободится воркер." if ru else
                                f"\nAll {n} workers are busy; {wait} task(s) wait before this one. The work starts when a worker is free.")
    reply(c, st, r, (f"Принято. Работаю над задачей и пришлю полный отчёт в эту ветку.\nСессия {sid[:8]}." if ru else
                     f"Accepted. I work on the task now and will send the full report to this thread.\nSession {sid[:8]}.")
          + ("" if not known else (" Контекст ветки загружен." if ru else " The earlier mail of this thread is in the session.")) + queue,
          auto=True, sign=True)
    who = people(c).get(sender)
    role = role_line(c, sender)
    prompt = (f"Email from {who + ' <' + sender + '>' if who else sender}\n{role}Subject: {subject}\nDate: {msg.get('Date')}\n"
              + ("Attachments saved:\n" + "\n".join(files) + "\n" if files else "") + f"\n{text}")
    log(event="request", sender=sender, subject=subject, session=sid, new=not known, text=text[:300], files=len(files),
        model=st["models"].get(sid, "default"))
    with lock:
        st["last"][sid] = r
        if r["sender"] not in st["senders"].setdefault(sid, []):
            st["senders"][sid].append(r["sender"])
    return (r, prompt)   # main() runs the turn in the worker pool; the check and the Accepted reply do not wait for a free worker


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
            with lock:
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
        # The agent itself can schedule an inject, so it is not "the owner". Its role is the lowest role of all senders of
        # the thread: a check that a user turn scheduled stays a user check after an admin writes in the same thread.
        c = cfg()
        senders = st["senders"].get(sid) or [r["sender"]]
        low = next((x for x in senders if x not in admins(c)), senders[0])
        yield f"inject-{name}", r, ("Message typed in a shell on this server or scheduled by the agent in this thread (not an email). "
                                    f"Thread senders: {', '.join(senders)}\n{role_line(c, low)}\n{j['text']}")


def main():
    st = load_state()
    c = cfg()
    log(event="start", version=VERSION, mailbox=c["AGENT_ADDRESS"], mail_in=c["MAIL_IN"], mail_out=c["MAIL_OUT"], resume=len(st["running"]), queued=len(st["queued"]))
    pool = concurrent.futures.ThreadPoolExecutor(int(c["WORKERS"]))

    def guarded(fn, label, *a):
        def run():
            try:
                result = fn(*a)
            except Exception as x:  # one bad mail must not stop the service
                result = f"error: {type(x).__name__}: {x}"
                log(event="error", id=label, error=result)
                notify(cfg(), f"pi-my-last-email error on {label}: {type(x).__name__}: {x}")
            finally:
                with lock:
                    busy[0] -= 1
            if isinstance(result, str):
                pg_result(cfg(), label, result)
        with lock:
            busy[0] += 1
        pool.submit(run)

    def accept(rid, raw):   # in the poll loop: trust check, commands and the Accepted reply; only the Pi turn waits for a worker
        try:
            result = handle(rid, raw, st)
        except Exception as x:
            result = f"error: {type(x).__name__}: {x}"
            log(event="error", id=rid, error=result)
            notify(cfg(), f"pi-my-last-email error on {rid}: {type(x).__name__}: {x}")
        if isinstance(result, tuple):
            with lock:   # kept until the turn starts: a restart while the task waits in the queue must not lose it
                st["queued"][rid] = {"r": result[0], "prompt": result[1], "t": time.time()}
                save_state(st)
            guarded(turn, rid, st, rid, *result)
            result = "accepted"
        pg_result(cfg(), rid, result)

    # After a restart: per thread, the stopped turn first, then the queued mail in arrival order, in one worker job,
    # so that two workers cannot take the turns of one thread out of order.
    jobs = {}
    for rid, r in list(st["running"].items()):
        log(event="resume", session=r["sid"], subject=r["subject"])
        jobs.setdefault(r["sid"], []).append((rid, r, RESUME, True))
    for rid, q in sorted(st["queued"].items(), key=lambda x: x[1].get("t", 0)):
        log(event="requeue", session=q["r"]["sid"], subject=q["r"]["subject"])
        jobs.setdefault(q["r"]["sid"], []).append((rid, q["r"], q["prompt"], False))

    def in_order(items):
        for rid, r, prompt, resume in items:
            try:
                turn(st, rid, r, prompt, resume)
            except Exception as x:   # one bad turn must not stop the next turns of the thread
                log(event="error", id=rid, error=f"{type(x).__name__}: {x}")
                notify(cfg(), f"pi-my-last-email error on {rid}: {type(x).__name__}: {x}")
    for sid, items in jobs.items():
        guarded(in_order, sid, items)
    if st["running"]:
        notify(c, f"pi-my-last-email restarted; it continues {len(st['running'])} stopped turns: "
               + "; ".join(r["subject"] for r in st["running"].values()))

    fails = 0
    while True:
        c = cfg()
        with lock:   # a sign-in link that nobody answered
            expired = [(w, logins.pop(w)) for w, lg in list(logins.items()) if time.time() - lg.t0 > 15 * 60]
        for who, lg in expired:
            lg.close()
            log(event="connect_expired", sender=who, provider=lg.provider)
        with lock:
            merge_new_threads(st)
        for rid, r, prompt in injected(st):
            guarded(turn, rid, st, rid, r, prompt)
        try:
            for rid, raw in FETCH[c["MAIL_IN"]](c, st):
                with lock:
                    if rid in st["seen"]:
                        continue
                    st["seen"].append(rid)  # mark first: a crash must not run a task twice
                    save_state(st)
                accept(rid, raw)
            save_state(st)
            fails = 0
        except Exception as x:
            fails += 1
            log(event="poll_error", error=f"{type(x).__name__}: {x}")
            if fails == max(1, 1800 // int(c["POLL"])):
                notify(c, f"pi-my-last-email cannot read the mailbox for 30 min: {type(x).__name__}: {x}")
        time.sleep(int(c["POLL"]))


# ---- CLI ----
def cli_send(argv):
    ap = argparse.ArgumentParser(prog="pi-my-last-email send")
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
        sys.exit("usage: pi-my-last-email inject SESSION_ID_OR_PREFIX TEXT")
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
    line(bool(admins(c)) and admins(c) <= allowed(c), f"ADMINS = {', '.join(sorted(admins(c))) or '(set, but no address: nobody can send commands)'}"
         + ("" if c.get("ADMINS_SET") else " (all allowed senders)"))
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
        elif c["MAIL_IN"] == "resend":
            n = len(resend_api(c, "emails/receiving?limit=1").get("data", []))
            line(True, f"Resend inbound API answers ({n} mail listed)")
        else:
            import psycopg
            t = re.sub(r"[^\w.]", "", c["INBOUND_TABLE"])
            with psycopg.connect(c["INBOUND_DB_URL"], connect_timeout=30) as db:
                n = db.execute(f"select count(*) from {t} where processed_at is null").fetchone()[0]
            line(True, f"inbound table {t}: {n} new rows")
    except Exception as x:
        line(False, f"inbound {c['MAIL_IN']}: {type(x).__name__}: {x}")
    try:
        if c["MAIL_OUT"] == "smtp":
            smtp_connect(c).quit()
            line(True, f"SMTP login {c.get('SMTP_HOST') or c.get('IMAP_HOST', '').replace('imap', 'smtp', 1)}:{c['SMTP_PORT']}")
        else:
            key = {"resend": "RESEND_API_KEY", "sendgrid": "SENDGRID_API_KEY"}[c["MAIL_OUT"]]
            line(bool(c.get(key)), f"{key} is set (outbound is not tested without a send)")
    except Exception as x:
        line(False, f"outbound {c['MAIL_OUT']}: {type(x).__name__}: {x}")
    pi = pi_bin(c)
    line(os.path.exists(pi), f"pi at {pi}")
    models = [("MODEL", c.get("MODEL")), ("FALLBACK_MODEL", c.get("FALLBACK_MODEL"))] + sorted(aliases(c).items())
    if not c.get("MODEL"):
        line(False, "MODEL is empty: run 'pi-my-last-email login', or mail /connect to the agent")
    for name, model in models:
        if model:
            good, why = model_ready(c, model)
            line(good, f"{name} {model}: {why[0]}")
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
