"""STRATA BULGARICA. Single-origin ASGI gateway."""
import argparse
from contextlib import asynccontextmanager, closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import getpass
import hashlib
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo
import re
import secrets
import sqlite3
import time
from urllib.parse import parse_qsl, urlsplit

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
import analytics
import intelligence
import lab
import budget
import bridge
import editions

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("STRATA_DB", ROOT / "var/strata.sqlite3")).resolve()
ORIGIN = os.environ.get("STRATA_ORIGIN", "http://127.0.0.1:8000").rstrip("/")
SECURE = ORIGIN.startswith("https://")
LOCAL = urlsplit(ORIGIN).hostname in ("localhost", "127.0.0.1", "::1")
COOKIE = "__Host-strata" if SECURE else "strata"
ADMIN, EDITOR, ANALYST = "System Administrator", "Editor", "Analyst"
MANAGER, MEMBER = "Institutional Administrator", "Institutional Subscriber"
STAFF = [ADMIN, EDITOR, ANALYST]
ROLES = ["Trial User", "Individual Subscriber", MEMBER, MANAGER, ANALYST, EDITOR, ADMIN]
PLANS = ["Trial Access", "Individual Access", "Institutional Access",
         "Diplomatic Mission Access", "Custom Research", "Bespoke Briefings"]
PRODUCTS = ["Strategic Review", "Sofia Brief", "Strategic Alert", "Commitment Monitor",
            "Strategic Outlook", "Annual Assessment", "Sofia Decision Review"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS portal_meta(name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plans(name TEXT PRIMARY KEY, enabled INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS accounts(
 email TEXT PRIMARY KEY, password TEXT NOT NULL, role TEXT NOT NULL,
 institution TEXT NOT NULL, enabled INTEGER DEFAULT 1, alerts TEXT DEFAULT 'Dashboard only',
 created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS access_terms(
 principal TEXT PRIMARY KEY, plan TEXT REFERENCES plans(name), starts TEXT, ends TEXT, state TEXT);
CREATE TABLE IF NOT EXISTS sessions(
 hash TEXT PRIMARY KEY, email TEXT REFERENCES accounts(email), expires INTEGER, csrf TEXT);
CREATE TABLE IF NOT EXISTS resets(
 email TEXT PRIMARY KEY REFERENCES accounts(email), hash TEXT UNIQUE, expires INTEGER);
CREATE TABLE IF NOT EXISTS rate_limits(bucket TEXT PRIMARY KEY, count INTEGER, expires INTEGER);
CREATE TABLE IF NOT EXISTS bookmarks(
 email TEXT REFERENCES accounts(email), category TEXT, item TEXT, title TEXT,
 PRIMARY KEY(email,category,item));
CREATE TABLE IF NOT EXISTS enquiries(
 id INTEGER PRIMARY KEY, email TEXT, institution TEXT, plan TEXT, note TEXT,
 stage TEXT DEFAULT 'New', created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS payments(
 ref TEXT PRIMARY KEY, principal TEXT, cents INTEGER, channel TEXT, state TEXT,
 billing TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS publications(
 id INTEGER PRIMARY KEY, series TEXT, version INTEGER, product TEXT, title TEXT, period TEXT,
 body TEXT, evidence TEXT, stage TEXT, author TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
 folder TEXT, UNIQUE(series,version));
CREATE TABLE IF NOT EXISTS publication_files(
 publication INTEGER REFERENCES publications(id), edition TEXT, ext TEXT, filename TEXT, sha256 TEXT,
 PRIMARY KEY(publication,edition,ext));
CREATE TABLE IF NOT EXISTS edition_links(
 publication INTEGER REFERENCES publications(id), object_id TEXT, PRIMARY KEY(publication,object_id));
CREATE INDEX IF NOT EXISTS edition_by_record ON edition_links(object_id);
CREATE TABLE IF NOT EXISTS watched_versions(
 email TEXT REFERENCES accounts(email), item TEXT, seen INTEGER, PRIMARY KEY(email,item));
CREATE TABLE IF NOT EXISTS commissions(
 id INTEGER PRIMARY KEY, institution TEXT NOT NULL, question TEXT NOT NULL, deadline TEXT NOT NULL,
 stage TEXT NOT NULL DEFAULT 'Received', edition INTEGER REFERENCES publications(id),
 revision INTEGER NOT NULL DEFAULT 1, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS commission_scope ON commissions(institution,stage,deadline);
CREATE TABLE IF NOT EXISTS commission_history(
 request INTEGER REFERENCES commissions(id), revision INTEGER NOT NULL, stage TEXT NOT NULL,
 note TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(request,revision));
CREATE TABLE IF NOT EXISTS logbook(
 id INTEGER PRIMARY KEY, actor TEXT, event TEXT, subject TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO portal_meta VALUES('schema','1');
"""

def connect():
    db = sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA recursive_triggers=ON")
    return db

def demo(db):
    return bool(db.execute("SELECT 1 FROM portal_meta WHERE name='demo'").fetchone())

def initialise(new_demo=False):
    if not LOCAL and not SECURE:
        raise RuntimeError("An external origin must use HTTPS.")
    if DB.is_relative_to(ROOT / "public"):
        raise RuntimeError("The database must be outside the public directory.")
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(connect()) as db, db:
        db.executescript(SCHEMA)
        if "audience" not in {row[1] for row in db.execute("PRAGMA table_info(publications)")}:
            db.execute("ALTER TABLE publications ADD COLUMN audience TEXT NOT NULL DEFAULT ''")
        os.chmod(DB, 0o600)
        db.executemany("INSERT OR IGNORE INTO plans VALUES(?,1)", [(n,) for n in PLANS])
        if new_demo:
            db.execute("INSERT INTO portal_meta VALUES('demo','1')")
        analytics.init(db,include_private=not demo(db))
        if not demo(db):
            synchronise(db,"Startup")
        for key, actor in db.execute("""SELECT p.id,h.author FROM an_objects p JOIN an_history h ON h.id=p.id AND h.v=1
                LEFT JOIN lab_referral l ON p.id=l.proposal LEFT JOIN lab_exception g ON p.id=g.proposal
                WHERE p.kind='Proposal' AND l.proposal IS NULL AND g.proposal IS NULL""").fetchall():
            db.execute("SAVEPOINT old_receipt")
            try:
                lab.refer(db,key,actor)
            except (ValueError,TypeError,KeyError) as exc:
                db.execute("ROLLBACK TO old_receipt")
                db.execute("INSERT INTO lab_exception(proposal,reason) VALUES(?,?)",
                           (key,"Review legacy source and submit an unambiguous passage. "+type(exc).__name__))
            db.execute("RELEASE old_receipt")
        intelligence.init(db)
        intelligence.search_index(db)
        budget.setup(db)
        if demo(db) and not LOCAL:
            raise RuntimeError("A demonstration database cannot be deployed.")

def synchronise(db,actor):
    require(not demo(db))
    private=editions.import_private(db,ROOT/"protected"/"sources")
    counts=bridge.run(db,ROOT/"protected"/"index")
    counts["private_editions"]=private
    log(db,actor,"Intake",json.dumps(counts))
    return counts

def snapshot(target, source=None):
    target = Path(target)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    target.touch(mode=0o600, exist_ok=False)
    try:
        with closing(sqlite3.connect(source or DB)) as src, closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or not dst.execute(
                "SELECT 1 FROM portal_meta WHERE name='schema' AND value='1'"
            ).fetchone():
                raise RuntimeError("Invalid snapshot")
    except Exception:
        target.unlink()
        raise

def restore(source):
    if not Path(source).is_file():
        raise FileNotFoundError(source)
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = DB.with_name("restore-" + secrets.token_hex(8))
    snapshot(temp, source)
    with closing(sqlite3.connect(temp)) as db, db:
        db.execute("DELETE FROM sessions")
        db.execute("DELETE FROM resets")
    if DB.exists():
        snapshot(DB.with_name("before-restore-" + secrets.token_hex(8) + ".sqlite3"))
    if any(Path(str(DB) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise RuntimeError("Stop the service and close database connections first.")
    os.replace(temp, DB)

class Invalid(Exception):
    def __init__(self, message, code=400):
        self.code = code
        super().__init__(message)

def require(condition, message="Permission denied.", code=403):
    if not condition:
        raise Invalid(message, code)

def field(data, name, size=240, optional=False):
    value = data.get(name, "")
    require(isinstance(value, str) and len(value)<=size and (optional or value.strip())
            and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value),
            f"Check the {name.replace('_',' ')} field.",422)
    return value.strip()

def one(value, choices):
    require(value in choices, "Invalid selection.",422)
    return value

def address(data):
    email = field(data, "email",254).lower()
    require(re.fullmatch(r"[a-z0-9._+%-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+",email), "Check the email address.",422)
    return email

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def password(value, salt=None):
    if not salt:
        require(isinstance(value,str) and 14<=len(value)<=256, "Use a password of 14–256 characters.",422)
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.scrypt(value.encode(),salt=salt.encode(),n=2**14,r=8,p=5).hex()

def check(value, stored):
    return secrets.compare_digest(password(value, stored.split("$")[0] or "0"*32),stored)

def limit(db, key, cap, seconds=60):
    now = int(time.time())
    db.execute("DELETE FROM rate_limits WHERE expires<=?",(now,))
    count = db.execute("""INSERT INTO rate_limits VALUES(?,1,?) ON CONFLICT(bucket)
        DO UPDATE SET count=count+1 RETURNING count""", (digest(key),now+seconds)).fetchone()[0]
    db.commit()
    require(count <= cap, "Request limit reached. Please try again later.",429)

def log(db, actor, event, subject=""):
    db.execute("INSERT INTO logbook(actor,event,subject) VALUES(?,?,?)",(actor,event,str(subject)[:300]))

def rows(db, sql, *args):
    return list(map(dict, db.execute(sql,args)))

def account(db, email):
    found = rows(db,"SELECT email,role,institution,enabled,alerts,created FROM accounts WHERE email=?",email)
    require(found, "Account unavailable.",404)
    return found[0]

def principal(user):
    if user["role"] in (MEMBER,MANAGER):
        return "Institution · " + user["institution"]
    return user["email"]

def terms(db, user):
    result = rows(db,"SELECT * FROM access_terms WHERE principal=?",principal(user))
    return result[0] if result else {}

def active(user, term):
    today = date.today().isoformat()
    return user["enabled"] and (user["role"] in STAFF or (
        term.get("state")=="Active" and term["starts"]<=today<=term["ends"]))

def revoke(db, email):
    db.execute("DELETE FROM sessions WHERE email=?",(email,))
    db.execute("DELETE FROM resets WHERE email=?",(email,))

def issue(db, email):
    token = secrets.token_urlsafe(32)
    db.execute("INSERT OR REPLACE INTO resets VALUES(?,?,?)",(email,digest(token),time.time()+1800))
    return {"token":token, "message":"Deliver this one-use code securely. It expires in 30 minutes."}

def auth(db, route, data):
    if route=="access":
        db.execute("INSERT INTO enquiries(email,institution,plan,note) VALUES(?,?,?,?)",(
            address(data),field(data,"institution",180),field(data,"plan",100,True),field(data,"note",2000,True)))
        return {"ok":True}
    if route=="reset":
        found = db.execute("SELECT email FROM resets WHERE hash=? AND expires>?",
                           (digest(field(data,"token")),time.time())).fetchone()
        require(found, "The code is invalid or has expired.",400)
        email = found[0]
        db.execute("UPDATE accounts SET password=? WHERE email=?",(password(data.get("password")),email))
        revoke(db,email)
        log(db,email,"Password set")
        return {"message":"Password saved. Sign in with your new password."}
    email = address(data)
    row = db.execute("SELECT password,enabled FROM accounts WHERE email=?",(email,)).fetchone()
    if route=="forgot":
        if row and row[1]:
            db.execute("INSERT INTO enquiries(email,institution,plan,note) VALUES(?,?,?,?)",
                       (email,"","Password reset","Verify identity before issuing a code."))
        return {"message":"If the account is active, an administrator will review your request."}
    value = data.get("password")
    require(isinstance(value,str) and len(value)<=256 and check(value,row[0] if row else "")
            and row and row[1], "Unable to sign in with those details.",401)
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<?",(time.time(),))
    db.execute("INSERT INTO sessions VALUES(?,?,?,?)",
               (digest(token),email,time.time()+28800,secrets.token_urlsafe(24)))
    log(db,email,"Signed in")
    response = JSONResponse({"ok":True})
    response.set_cookie(COOKIE,token,max_age=28800,secure=SECURE,httponly=True,samesite="strict")
    return response

VISIBLE_EDITION = "(? OR (p.stage='Published' AND (p.audience='' OR p.audience=?)))"

def readership(user):
    assigned=user["institution"] if user["role"] in (MEMBER,MANAGER) else ""
    return (user["role"] in STAFF,assigned)

def institutions(db):
    return [r[0] for r in db.execute("""SELECT DISTINCT institution FROM accounts
            WHERE institution<>'' AND role IN (?,?) ORDER BY institution""",(MEMBER,MANAGER))]

FLOW = {"Received":["Accepted","Declined"], "Accepted":["In review","Declined"],
        "In review":["Accepted","Delivered","Declined"], "Delivered":["In review"], "Declined":[]}

def service_queue(db,user):
    staff=user["role"] in STAFF
    result=rows(db,"""SELECT c.*,p.title AS edition_title FROM commissions c LEFT JOIN publications p
        ON p.id=c.edition AND p.stage='Published' AND p.audience=c.institution
        WHERE ? OR c.institution=? ORDER BY c.stage IN ('Delivered','Declined'),c.deadline,c.id""",
        staff,user["institution"])
    index={r["id"]:r for r in result}
    for r in result:
        r["history"]=[]
        if not r["edition_title"]:
            r["edition"]=None
        if staff:
            r["moves"]=[v for v in FLOW[r["stage"]] if user["role"]!=ANALYST or v in ("Accepted","In review")]
    for event in rows(db,"""SELECT h.* FROM commission_history h JOIN commissions c ON c.id=h.request
            WHERE ? OR c.institution=? ORDER BY h.request,h.revision""",staff,user["institution"]):
        index[event["request"]]["history"].append(event)
    return result

def commission(db,user,op,data):
    if op=="commission":
        require(user["role"] in (MEMBER,MANAGER) and user["institution"])
        question=field(data,"question",1200)
        due=date.fromisoformat(field(data,"deadline",10))
        require(datetime.now(timezone.utc).date()<=due,"Choose today or a later date (UTC).",422)
        require(not db.execute("""SELECT 1 FROM commissions WHERE institution=? AND question=?
            AND deadline=? AND stage NOT IN ('Delivered','Declined')""",
            (user["institution"],question,due.isoformat())).fetchone(),"This request is already open.",409)
        key=db.execute("INSERT INTO commissions(institution,question,deadline) VALUES(?,?,?)",
            (user["institution"],question,due.isoformat())).lastrowid
        revision,stage,note=1,"Received","Awaiting editorial assessment."
    else:
        require(user["role"] in STAFF)
        key=int(field(data,"id",12))
        row=db.execute("SELECT * FROM commissions WHERE id=?",(key,)).fetchone()
        require(row,"Unknown request.",404)
        require(str(row["revision"])==field(data,"revision",12),"The request has changed. Refresh first.",409)
        stage=one(field(data,"stage"),FLOW[row["stage"]])
        require(user["role"]!=ANALYST or stage in ("Accepted","In review"))
        note=field(data,"note",600)
        edition=None
        if stage=="Delivered":
            edition=int(field(data,"edition",12))
            require(db.execute("""SELECT 1 FROM publications WHERE id=? AND audience=? AND stage='Published'
                AND folder IS NOT NULL""",(edition,row["institution"])).fetchone(),
                "Select a released edition for this institution.",422)
        revision=row["revision"]+1
        db.execute("UPDATE commissions SET stage=?,revision=?,edition=? WHERE id=?",(stage,revision,edition,key))
    db.execute("INSERT INTO commission_history(request,revision,stage,note) VALUES(?,?,?,?)",(key,revision,stage,note))
    log(db,user["email"],"Commission",str(key)+" / "+stage)
    return {"id":key,"message":f"Request {key} · {stage}"}

def details(db, user, csrf):
    role,email = user["role"],user["email"]
    term = terms(db,user)
    ok = active(user,term)
    owner = bool(db.execute("SELECT 1 FROM portal_meta WHERE name='owner' AND value=?",(email,)).fetchone())
    result = dict(user=user,csrf=csrf,term=term,active=bool(ok),demo=demo(db),staff=role in STAFF,owner=owner)
    if not ok:
        return result
    today=datetime.now(timezone.utc).date().isoformat()
    result["today"]=today
    if role in STAFF or (role in (MANAGER,MEMBER) and user["institution"]):
        result["commissions"]=service_queue(db,user)
    result["changes"]=[]
    for r in rows(db,"""SELECT o.id,o.v,o.data,h.data AS previous,w.seen FROM bookmarks b
        JOIN an_objects o ON b.item=o.id LEFT JOIN watched_versions w ON w.email=b.email AND w.item=b.item
        LEFT JOIN an_history h ON h.id=o.id AND h.v=w.seen
        WHERE b.email=? AND b.category='Watchlist' AND (o.released=1 OR ?)
        AND o.v>COALESCE(w.seen,0) ORDER BY o.at DESC,o.id""",email,role in STAFF):
        now=json.loads(r["data"])
        old=json.loads(r["previous"] or '{}')
        if role not in STAFF and not old.get("released"):
            old={}
        delta=[dict(field=k,before=old.get(k),after=now.get(k)) for k in
            ("status","confidence","summary","last_checked","next_review") if old and old.get(k)!=now.get(k)]
        result["changes"].append(dict(id=r["id"],title=now["title"],version=r["v"],
            baseline=bool(old),delta=delta))
    result["attention"]=rows(db,"""SELECT o.id,json_extract(o.data,'$.title') AS title,o.review AS due,
        o.kind FROM an_objects o WHERE o.review<>'' AND o.review<=? AND
        (? OR (o.released=1 AND EXISTS(SELECT 1 FROM bookmarks b WHERE b.email=? AND b.item=o.id
        AND b.category='Watchlist'))) ORDER BY o.review,o.id LIMIT 8""",today,role in STAFF,email)
    result.update(catalogue=analytics.catalogue(),kinds=analytics.KINDS,
                  bookmarks=rows(db,"""SELECT category,item,title FROM bookmarks WHERE email=? AND
                      (category='My briefings' OR EXISTS(SELECT 1 FROM an_objects o WHERE o.id=bookmarks.item AND (o.released OR ?))) AND
                      (category!='My briefings' OR EXISTS(SELECT 1 FROM publications p
                      WHERE p.id=bookmarks.item AND """+VISIBLE_EDITION+"))",email,role in STAFF,*readership(user)),
                  publications=rows(db,"""SELECT id,series,version,product,title,period,stage,audience,created,folder IS NOT NULL AS folder
                      FROM publications p WHERE """+VISIBLE_EDITION+" ORDER BY id DESC",*readership(user)))
    if role in STAFF:
        result.update(products=PRODUCTS,institutions=institutions(db),operations=analytics.dashboard(db),forms=analytics.forms(db,role),
                      samples=sorted(p.name for p in (ROOT/"protected").glob("*")
                                     if p.is_file() and p.suffix.lower() in (".pdf",".html") and not p.is_symlink()))
        result["operations"]["Last analytical action (UTC)"] = db.execute(
            "SELECT max(created) FROM logbook WHERE event='Analysis'").fetchone()[0] or "None recorded"
        result["operations"]["Service errors"] = db.execute(
            "SELECT count(*) FROM logbook WHERE event='Error'").fetchone()[0]
        result["operations"]["Database"] = "Connected"
        intake=db.execute("SELECT created,subject FROM logbook WHERE event='Intake' ORDER BY id DESC LIMIT 1").fetchone()
        if intake:
            result["operations"]["Last intake (UTC)"]=intake[0]
            counts=json.loads(intake[1])
            result["operations"]["New index entries at last intake"]=counts["indexed"]
            result["operations"]["New proposals at last intake"]=counts["proposals"]
        if result["demo"]:
            result["samples"] = []
    if role in (MANAGER,MEMBER):
        result["institution"]={
            "institution":user["institution"], "subscription":term["plan"], "access_until":term["ends"],
            "enabled_accounts":db.execute("""SELECT count(*) FROM accounts
                WHERE institution=? AND role IN (?,?) AND enabled=1""",(user["institution"],MANAGER,MEMBER)).fetchone()[0]}
    if role in (MANAGER,ADMIN):
        result["users"] = rows(db,"""SELECT email,institution,role,enabled,created FROM accounts
            WHERE ? OR (institution=? AND role IN (?,?)) ORDER BY email""",role==ADMIN,user["institution"],MEMBER,MANAGER)
    if role==ADMIN:
        result.update(roles=ROLES,terms=rows(db,"SELECT * FROM access_terms"),
                      payments=rows(db,"SELECT * FROM payments ORDER BY created DESC"),
                      plans=rows(db,"SELECT * FROM plans"),
                      leads=rows(db,"SELECT * FROM enquiries ORDER BY id DESC"),
                      audit=rows(db,"SELECT * FROM logbook ORDER BY id DESC LIMIT 200"),
                      backups=sorted(p.name for p in (DB.parent/"backups").glob("*.sqlite3")),
                      budget=budget.summary(db))
    return result

def users(db,user,op,data):
    admin = user["role"]==ADMIN
    require(admin or user["role"]==MANAGER)
    email = address(data)
    require(email!=user["email"],"Use account settings for your own details.",403)
    if op=="invite":
        role = one(data.get("role"),ROLES) if admin else MEMBER
        org = field(data,"institution",180) if admin and role in (MEMBER,MANAGER) else (
            user["institution"] if not admin else "")
        db.execute("INSERT INTO accounts(email,password,role,institution) VALUES(?,?,?,?)",(email,"",role,org))
        log(db,user["email"],op,email)
        return issue(db,email)
    target = account(db,email)
    require(admin or target["role"]==MEMBER and target["institution"]==user["institution"])
    require(not db.execute("SELECT 1 FROM portal_meta WHERE name='owner' AND value=?",(email,)).fetchone())
    if op=="code":
        require(admin)
        log(db,user["email"],op,email)
        return issue(db,email)
    if op=="role":
        require(admin)
        role = one(data.get("role"),ROLES)
        org = field(data,"institution",180) if role in (MEMBER,MANAGER) else ""
        db.execute("UPDATE accounts SET role=?,institution=? WHERE email=?",(role,org,email))
        db.execute("DELETE FROM bookmarks WHERE email=?",(email,))
    else:
        db.execute("UPDATE accounts SET enabled=1-enabled WHERE email=?",(email,))
    revoke(db,email)
    log(db,user["email"],op,email)
    return {"message":"Account updated."}

class SandboxProvider:
    @staticmethod
    def authorise(reference, cents):
        return "Test authorised"

def administration(db,email,op,data):
    subject = ""
    if op=="subscription":
        target = account(db,address(data))
        require(target["role"] not in STAFF,"Choose a subscriber.",422)
        plan = field(data,"plan",100)
        require(db.execute("SELECT 1 FROM plans WHERE name=? AND enabled=1",(plan,)).fetchone(),
                "Select an active plan.",422)
        start,end = [date.fromisoformat(field(data,k,10)) for k in ("starts","ends")]
        require(start<=end,"Check the access dates.",422)
        state = one(data.get("state"),["Active","Suspended","Terminated"])
        db.execute("INSERT OR REPLACE INTO access_terms VALUES(?,?,?,?,?)",(principal(target),plan,start.isoformat(),end.isoformat(),state))
        subject = f"{principal(target)} · {plan} · {state} · {start} to {end}"
    elif op=="plan":
        subject = field(data,"name",100)
        db.execute("INSERT OR REPLACE INTO plans VALUES(?,?)",(subject,one(data.get("state"),["Enabled","Retired"])=="Enabled"))
    elif op=="payment":
        target = account(db,address(data))
        ref = field(data,"reference",64)
        channel = one(data.get("channel"),["Test provider","Bank transfer"])
        amount = field(data,"euros",12)
        require(re.fullmatch(r"\d{1,8}(?:\.\d{1,2})?",amount) and Decimal(amount)>0,"Check the amount.",422)
        cents = int(Decimal(amount)*100)
        state = SandboxProvider.authorise(ref,cents) if channel=="Test provider" else "Awaiting confirmation"
        db.execute("INSERT INTO payments(ref,principal,cents,channel,state,billing) VALUES(?,?,?,?,?,?)",
                   (ref,principal(target),cents,channel,state,field(data,"billing",500)))
        subject = ref
    elif op=="confirm":
        subject = field(data,"reference",64)
        require(db.execute("""UPDATE payments SET state='Manually confirmed'
                WHERE ref=? AND channel='Bank transfer' AND state='Awaiting confirmation'""",(subject,)).rowcount,
                "No pending bank entry.",422)
    elif op=="stage":
        stage = one(data.get("stage"),["Contacted","In review","Approved","Closed"])
        subject = field(data,"id",16)
        require(db.execute("UPDATE enquiries SET stage=? WHERE id=?",(stage,subject)).rowcount,"Unknown enquiry.",404)
        subject += " · " + stage
    elif op=="sync":
        counts=synchronise(db,email)
        return {"message":"Intake complete. New index entries {indexed}, new proposals {proposals}.".format(**counts)}
    elif op=="budget":
        subject = one(data.get("plan"),["Economy","Standard","Professional","Extended"])
        budget.set_plan(db,subject)
    elif op=="backup":
        subject = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-")+secrets.token_hex(3)+".sqlite3"
        snapshot(DB.parent/"backups"/subject)
    else:
        raise Invalid("Unknown operation.",404)
    log(db,email,op,subject)
    return {"message":"Recorded."}

def remember_files(db,pid,paths,edition):
    for path in paths:
        path=Path(path)
        db.execute("INSERT INTO publication_files VALUES(?,?,?,?,?)",(
            pid,edition,path.suffix[1:],path.name,hashlib.sha256(path.read_bytes()).hexdigest()))

def verified(db,row,ext,edition):
    entry=db.execute("SELECT * FROM publication_files WHERE publication=? AND edition=? AND ext=?",
                     (row["id"],edition,ext)).fetchone()
    require(entry and row["folder"],"The file is unavailable.",404)
    folder=DB.parent/"editions"/row["folder"]
    path=(folder/"approved" if edition=="Approved" else folder)/entry["filename"]
    require(path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==entry["sha256"],
            "The file has failed integrity verification. Restore the original copy.",409)
    return path

def editorial_date(utc_value):
    instant=datetime.fromisoformat(utc_value).replace(tzinfo=timezone.utc)
    try:
        return instant.astimezone(ZoneInfo('Europe/Sofia')).date().isoformat()
    except KeyError:
        return instant.date().isoformat()


def publication(db,user,op,data):
    email,role = user["email"],user["role"]
    require(role in STAFF)
    prior = None
    if op!="draft" or data.get("id"):
        prior = db.execute("SELECT * FROM publications WHERE id=?",(field(data,"id",12),)).fetchone()
        require(prior,"Unknown publication.",404)
    if op=="draft":
        audience = field(data,"audience",180,True) if "audience" in data else (prior["audience"] if prior else "")
        require(not audience or audience in institutions(db),"Choose an existing institution.",422)
        require(not prior or audience==prior["audience"],"A revision must retain its circulation.",422)
        series = prior["series"] if prior else secrets.token_hex(12)
        version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM publications WHERE series=?",(series,)).fetchone()[0]
        product = one(data.get("product"),PRODUCTS)
        title,period = field(data,"title",200),field(data,"period",80)
        ids = list(dict.fromkeys(field(data,"evidence",2000).replace(",", " ").split()))
        require(0<len(ids)<=40,"Select 1–40 evidence records.",422)
        selected = [analytics.record(db,k,staff=False) for k in ids]
        require(all(selected),"Unknown evidence record.",422)
        body = field(data,"body",250000,True) or "\n\n".join(
            f"# {r['title']}\n{r['summary']} [E{i}]" for i,r in enumerate(selected,1))
        require(not re.search(r"[\u0400-\u04ff]",title+period+body),"Use English editorial text.",422)
        pid = db.execute("""INSERT INTO publications(series,version,product,title,period,body,evidence,stage,author,audience)
               VALUES(?,?,?,?,?,?,?,'Draft',?,?)""",(series,version,product,title,period,body,json.dumps(selected),email,audience)).lastrowid
        intelligence.pin(db,pid,selected)
        db.executemany("INSERT INTO edition_links VALUES(?,?)",[(pid,k) for k in ids])
    else:
        pid = prior["id"]
        stage = prior["stage"]
        if op in ("approve","publish"):
            problems=intelligence.checks(db,pid,prior["body"])
            require(not problems," / ".join(problems[:4]),409)
        if op=="render":
            require(stage=="Draft" and not prior["folder"],"Render a fresh draft.",422)
            folder = secrets.token_hex(16)
            out = DB.parent/"editions"/folder
            out.mkdir(parents=True,mode=0o700)
            paths = editions.draft(prior["product"],prior["title"],prior["period"],prior["version"],
                                  prior["body"],json.loads(prior["evidence"]),out,cutoff=editorial_date(prior["created"]))
            require(all(Path(p).is_file() for p in paths),"Rendering failed.",500)
            remember_files(db,pid,paths,"Draft")
            db.execute("UPDATE publications SET folder=? WHERE id=?",(folder,pid))
        else:
            require(role in (ADMIN,EDITOR))
            if op=="approve":
                require(stage=="Draft" and prior["folder"],"Render and check both files first.",422)
                for ext in ("html","pdf"):
                    verified(db,prior,ext,"Draft")
                stage="Approved"
            elif op=="publish":
                require(role==ADMIN and db.execute("SELECT 1 FROM portal_meta WHERE name='owner' AND value=?",(email,)).fetchone())
                require(stage=="Approved" and data.get("consent")=="Release to subscribers","Approval required.",422)
                audience=prior["audience"]
                require(data.get("audience","")==audience and (not audience or audience in institutions(db)),
                        "Confirm the current circulation before release.",422)
                db.execute("UPDATE publications SET stage='Archived' WHERE series=? AND stage='Published'",(prior["series"],))
                if not demo(db):
                    for ext in ("html","pdf"):
                        verified(db,prior,ext,"Draft")
                    out = DB.parent/"editions"/prior["folder"]/"approved"
                    out.mkdir(mode=0o700,exist_ok=True)
                    paths=editions.draft(prior["product"],prior["title"],prior["period"],prior["version"],
                                   prior["body"],json.loads(prior["evidence"]),out,signed=True,cutoff=editorial_date(prior["created"]))
                    remember_files(db,pid,paths,"Approved")
                stage="Published"
            else:
                stage="Archived"
            db.execute("UPDATE publications SET stage=? WHERE id=?",(stage,pid))
    if op in ("archive","publish"):
        withdrawn=rows(db,"""SELECT c.id,c.revision FROM commissions c JOIN publications p
             ON c.edition=p.id WHERE p.stage='Archived' AND c.stage='Delivered'""")
        for r in withdrawn:
            db.execute("UPDATE commissions SET stage='In review',edition=NULL,revision=revision+1 WHERE id=?",(r["id"],))
            db.execute("INSERT INTO commission_history(request,revision,stage,note) VALUES(?,?,?,?)",
                (r["id"],r["revision"]+1,"In review","Edition withdrawn or superseded. Editorial review reopened."))
            log(db,email,"Commission reopened",r["id"])
    log(db,email,op,pid)
    return {"message":f"Publication {pid} updated.","id":pid}

def handle(db,request,data):
    route = request.path_params["route"]
    post = request.method=="POST"
    if route in ("login","reset","forgot","access"):
        require(post,"Use POST.",405)
        limit(db,route+request.client.host,12,300)
        if route=="login":
            limit(db,route+address(data),8,300)
        db.execute("BEGIN IMMEDIATE")
        return auth(db,route,data)
    if post:
        db.execute("BEGIN IMMEDIATE")
    sid = digest(request.cookies.get(COOKIE,""))
    session = db.execute("SELECT * FROM sessions WHERE hash=? AND expires>?",(sid,time.time())).fetchone()
    require(session,"Please sign in.",401)
    email = session["email"]
    user = account(db,email)
    role = user["role"]
    staff = role in STAFF
    require(user["enabled"])
    if post:
        require(secrets.compare_digest(request.headers.get("x-csrf","").encode(),session["csrf"].encode()))
    if route=="me" and not post:
        return details(db,user,session["csrf"])
    if post and route in ("logout","password"):
        if route=="password":
            require(isinstance(data.get("current"),str) and len(data["current"])<=256 and check(data["current"],db.execute("SELECT password FROM accounts WHERE email=?",(email,)).fetchone()[0]))
            db.execute("UPDATE accounts SET password=? WHERE email=?",(password(data.get("password")),email))
            revoke(db,email)
        db.execute("DELETE FROM sessions WHERE hash=?",(sid,))
        log(db,email,route)
        result=JSONResponse({"ok":True})
        result.delete_cookie(COOKIE,secure=SECURE,httponly=True,samesite="strict")
        return result
    require(active(user,terms(db,user)),"Your access is inactive. Please contact the administrator.",403)
    if route=="originals" and not post:
        require(staff and not demo(db))
        import archive_search
        return archive_search.dashboard(ROOT/"protected"/"staging"/"originals.sqlite3",data)
    if route=="gaps" and not post:
        require(staff)
        return lab.gaps(db)
    if route=="packets" and not post:
        require(staff and not demo(db))
        import packet_review
        return packet_review.dashboard(ROOT/"protected"/"staging"/"packets.sqlite3",data)
    if route=="countercheck":
        require(staff)
        import challenge
        if not post:
            if data.get("mode")=="opportunities":
                return {"rows":challenge.opportunities(db)}
            return challenge.search(db,data)
        result=challenge.create(db,user,data)
        log(db,email,"Competing hypotheses",json.dumps(result["ids"]))
        return result
    if route=="lab":
        require(staff)
        if not post:
            return dict(lab.dashboard(db,data),originals=not demo(db) and
                        (ROOT/"protected"/"staging"/"originals.sqlite3").is_file(),packets=not demo(db) and
                        (ROOT/"protected"/"staging"/"packets.sqlite3").is_file())
        result=lab.command(db,user,data)
        log(db,email,"Evidence lab",data["action"]+" "+result.get("id",""))
        return result
    if route=="rehearsal" and not post:
        require(staff)
        import rehearsal
        which=one(data.get("case"),["decision","forecast"])
        ext=one(data.get("ext"),["pdf","html"])
        document=rehearsal.prepare(db)[int(which=="forecast")]
        body=editions.pdf(document) if ext=="pdf" else editions.html(document)
        return Response(body,media_type="application/pdf" if ext=="pdf" else "text/html",
            headers={"Content-Disposition":"attachment; filename=strata-"+which+"-draft."+ext})
    if not post:
        if route=="intelligence":
            require(staff)
            return dict(intelligence.queue(db),impact=intelligence.impact(db))
        if route=="trace":
            key=field(data,"id")
            require(db.execute("SELECT 1 FROM an_objects WHERE id=? AND (released=1 OR ?)",(key,staff)).fetchone(),"Record unavailable.",404)
            result=intelligence.trace(db,key,staff)
            if staff:
                result["impacts"]=rows(db,"""SELECT i.version, json_extract(s.meta,'$.title') AS source,
                    i.n AS referral,i.signal,i.reason,r.decision,r.reason AS rationale,s.created AS received_utc
                    FROM lab_impact i JOIN lab_source s ON s.id=i.source LEFT JOIN lab_review r ON r.impact=i.n
                    WHERE i.target=? ORDER BY i.n DESC LIMIT 100""",key)
                result["trail"]=rows(db,"SELECT * FROM intel_reviews WHERE target=? ORDER BY n DESC",key)
            return result
        if route=="preflight":
            require(staff)
            pid=int(field(data,"id",12))
            row=db.execute("SELECT body FROM publications WHERE id=?",(pid,)).fetchone()
            require(row,"Edition unavailable.",404)
            return dict(issues=intelligence.checks(db,pid,row[0]),pins=rows(db,
                "SELECT target,basis,review FROM intel_pins WHERE edition=?",pid))
        if route=="search":
            found=intelligence.find(db,field(data,"q",180),staff,field(data,"kind",100,True),
                field(data,"confidence",100,True),max(0,int(data.get("offset","0"))))
            keys=("id","kind","title","status","summary","confidence","last_checked")
            matches=[]
            for row in found[:50]:
                r=analytics.record(db,row[0],staff=staff)
                matches.append({k:r.get(k) for k in keys})
            return {"rows":matches,"more":len(found)>50}
        if route=="tool":
            number = int(field(data,"n",2))
            require(1<=number<=20,"Unknown instrument.",404)
            return analytics.instrument(db,number,staff=staff,q=field(data,"q",250,True),offset=max(0,int(data.get("offset","0"))))
        if route=="record":
            result = analytics.record(db,field(data,"id"),staff=staff)
            require(result,"Record unavailable.",404)
            result["editions"]=rows(db,"""SELECT p.id,p.product,p.title,p.stage,p.version,p.audience
                FROM publications p JOIN edition_links e ON p.id=e.publication
                WHERE object_id=? AND """+VISIBLE_EDITION,result["id"],*readership(user))
            return result
        if route=="sample":
            require(staff and not demo(db))
            name = field(data,"name")
            path = ROOT/"protected"/name
            require(path.name==name and path.suffix in (".pdf",".html") and path.is_file() and not path.is_symlink(),
                    "Sample unavailable.",404)
            return FileResponse(path,filename=name)
        if route in ("edition","file"):
            row = db.execute("SELECT * FROM publications p WHERE id=? AND "+VISIBLE_EDITION,
                             (field(data,"id",12),*readership(user))).fetchone()
            require(row,"Publication unavailable.",404)
            if route=="edition":
                require(staff)
                return dict(row,files=rows(db,"SELECT edition,ext,filename,sha256 FROM publication_files WHERE publication=?",row["id"]))
            ext = one(data.get("ext"),["pdf","html"])
            require(row["folder"],"Render this edition first.",404)
            which=db.execute("SELECT 1 FROM publication_files WHERE publication=? AND edition='Approved'",(row["id"],)).fetchone()
            path=verified(db,row,ext,"Approved" if which else "Draft")
            return FileResponse(path,filename=path.name)
        raise Invalid("Unknown resource.",404)
    if route=="challenge":
        key=intelligence.submit(db,user,data,field,require)
        log(db,email,"Editorial challenge",key)
        return {"message":"Review recorded. Check affected editions before release.","id":key}
    if route=="analysis":
        require(staff)
        result=analytics.action(db,data,role,email)
        log(db,email,"Analysis",data.get("action"))
        return result
    if route in ("commission","commission-stage"):
        return commission(db,user,route,data)
    if route=="acknowledge":
        item=field(data,"item")
        current=db.execute("""SELECT o.v FROM an_objects o JOIN bookmarks b ON b.item=o.id
            WHERE b.category='Watchlist' AND b.email=? AND o.id=? AND (o.released=1 OR ?)""",
            (email,item,staff)).fetchone()
        require(current,"Record unavailable.",404)
        require(field(data,"version",12)==str(current[0]),"A new revision is available. Refresh first.",409)
        db.execute("INSERT OR REPLACE INTO watched_versions VALUES(?,?,?)",(email,item,current[0]))
        return {"message":"Revision marked as read."}
    if route=="preference":
        mode = one(data.get("alerts"),["Dashboard only","Watchlist on dashboard","Off"])
        db.execute("UPDATE accounts SET alerts=? WHERE email=?",(mode,email))
    elif route=="bookmark":
        item = field(data,"item")
        category = one(data.get("category"),["Saved","Watchlist","My briefings"])
        if not db.execute("DELETE FROM bookmarks WHERE email=? AND category=? AND item=?",(email,category,item)).rowcount:
            if category=="My briefings":
                record = db.execute("SELECT title FROM publications p WHERE id=? AND "+VISIBLE_EDITION,(item,*readership(user))).fetchone()
            else:
                record = analytics.record(db,item,staff=staff)
            require(record,"Record unavailable.",404)
            db.execute("INSERT INTO bookmarks VALUES(?,?,?,?)",(email,category,item,record["title"]))
        if category=="Watchlist":
            db.execute("DELETE FROM watched_versions WHERE email=? AND item=?",(email,item))
            db.execute("""INSERT INTO watched_versions SELECT b.email,b.item,o.v FROM bookmarks b
                JOIN an_objects o ON o.id=b.item WHERE b.email=? AND b.item=? AND b.category='Watchlist'""",(email,item))
    elif route in ("invite","role","toggle","code"):
        return users(db,user,route,data)
    elif route in ("draft","render","approve","publish","archive"):
        return publication(db,user,route,data)
    else:
        require(role==ADMIN)
        return administration(db,email,route,data)
    return {"ok":True}

def process(request,data):
    with closing(connect()) as db:
        try:
            with db:
                limit(db,"all"+request.client.host,360)
                response = handle(db,request,data)
                return response if isinstance(response,Response) else JSONResponse(response)
        except Invalid as exc:
            return JSONResponse({"error":str(exc)},status_code=exc.code)
        except sqlite3.IntegrityError:
            return JSONResponse({"error":"A record conflicts with existing data."},status_code=409)
        except PermissionError:
            return JSONResponse({"error":"Permission denied."},status_code=403)
        except (ValueError,TypeError,KeyError,OverflowError) as exc:
            message = str(exc)[:240] if request.path_params["route"] in ("analysis","challenge","trace","lab","countercheck","packets") and isinstance(exc,ValueError) else "Check the submitted values."
            return JSONResponse({"error":message},status_code=422)
        except Exception as exc:
            with db:
                log(db,"Service","Error",request.path_params["route"]+" · "+type(exc).__name__)
            return JSONResponse({"error":"Operation failed. Consult the operations log."},status_code=500)

async def api(request):
    data = dict(request.query_params)
    if request.method=="POST":
        if request.headers.get("origin")!=ORIGIN:
            return JSONResponse({"error":"Invalid request origin."},status_code=403)
        maximum = 550000
        if request.path_params['route']=='lab':
            # Avoid buffering large files unless the session and CSRF token are valid.
            with closing(connect()) as db:
                row=db.execute("""SELECT s.csrf,a.role,a.enabled FROM sessions s JOIN accounts a ON s.email=a.email
                        WHERE s.hash=? AND s.expires>?""",(digest(request.cookies.get(COOKIE,"")),time.time())).fetchone()
                if not row or row[1] not in STAFF or not row[2] or not secrets.compare_digest(
                        request.headers.get("x-csrf","").encode(),row[0].encode()):
                    return JSONResponse({"error":"Staff access required."},status_code=403)
            maximum=22500000
        raw = bytearray()
        async for block in request.stream():
            if len(raw)+len(block)>maximum:
                return JSONResponse({"error":"Request too large."},status_code=413)
            raw.extend(block)
        try:
            if request.headers.get("content-type","").split(";")[0]=="application/x-www-form-urlencoded":
                data = dict(parse_qsl(raw.decode(),max_num_fields=50))
            else:
                data = json.loads(raw)
            if len(raw)>550000 and (not isinstance(data,dict) or data.get("action")!="upload"):
                raise ValueError()
            if not isinstance(data,dict) or not all(isinstance(v,str) for v in data.values()):
                raise ValueError()
        except (ValueError,RecursionError):
            return JSONResponse({"error":"Expected a form with text fields."},status_code=400)
    return await run_in_threadpool(process,request,data)

async def health(request):
    with closing(connect()) as db:
        ok = bool(db.execute("SELECT 1 FROM portal_meta WHERE name='schema'").fetchone())
    return JSONResponse({"service":"strata","status":"ok" if ok else "unavailable"},status_code=200 if ok else 503)

async def portal(request):
    return FileResponse(ROOT/(request.url.path[1:] if "." in request.url.path else "portal.html"))

@asynccontextmanager
async def startup(app):
    initialise()
    yield

app = Starlette(lifespan=startup,routes=[
    Route("/health",health),Route("/portal",portal),Route("/portal.js",portal),Route("/portal.css",portal),
    Route("/api/{route}",api,methods=["GET","POST"]),
    Mount("/",app=StaticFiles(directory=ROOT/"public",html=True,check_dir=False))
])

async def protection(request,call_next):
    if request.headers.get("host")!=urlsplit(ORIGIN).netloc:
        return JSONResponse({"error":"Use the configured service address."},status_code=400)
    result = await call_next(request)
    result.headers.update({
        "Content-Security-Policy":"default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        "X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Referrer-Policy":"no-referrer",
        "Permissions-Policy":"camera=(), microphone=(), geolocation=()","Cache-Control":"no-store"})
    return result

app.add_middleware(BaseHTTPMiddleware,dispatch=protection)

def bootstrap(db,mode,email=None):
    if mode=="demo":
        require(LOCAL and not db.execute("SELECT 1 FROM accounts").fetchone(),
                "Use a fresh, separate local demonstration database.")
        require(demo(db),"Use a separate demonstration database.")
    if mode=="recover":
        row=db.execute("SELECT value FROM portal_meta WHERE name='owner'").fetchone()
        require(row,"No owner account.")
        revoke(db,row[0])
        print(issue(db,row[0])["token"])
        log(db,"Operator","Owner recovery")
        return
    for i,role in enumerate(ROLES if mode=="demo" else [ADMIN]):
        address_ = f"demo{i+1}@example.invalid" if mode=="demo" else address({"email":email})
        key = secrets.token_urlsafe(20) if mode=="demo" else getpass.getpass("Owner password (14–256 characters) > ")
        org = "Demonstration only" if role in (MEMBER,MANAGER) else ""
        db.execute("INSERT INTO accounts(email,password,role,institution) VALUES(?,?,?,?)",
                   (address_,password(key),role,org))
        if role==ADMIN:
            db.execute("INSERT INTO portal_meta VALUES('owner',?)",(address_,))
        elif role not in STAFF:
            db.execute("INSERT OR REPLACE INTO access_terms VALUES(?,?,?,?,?)",
                       (principal(account(db,address_)),PLANS[min(i,2)],date.today().isoformat(),
                        (date.today()+timedelta(days=30)).isoformat(),"Active"))
        if mode=="demo":
            print(role,address_,key)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["serve","init","owner","recover","demo","backup","restore"])
    parser.add_argument("argument",nargs="?")
    args=parser.parse_args()
    if args.command in ("owner","backup","restore") and not args.argument:
        parser.error("Provide an email address or a file path.")
    if args.command=="serve":
        import uvicorn
        uvicorn.run(app,host="127.0.0.1",port=urlsplit(ORIGIN).port or 8000,proxy_headers=False)
    elif args.command=="restore":
        restore(args.argument)
    elif args.command=="backup":
        if not DB.is_file():
            parser.error("No database to back up.")
        snapshot(args.argument)
    else:
        if args.command=="demo" and (DB.exists() or not LOCAL):
            parser.error("Use a new database file and a loopback service origin for demonstration accounts.")
        initialise(new_demo=args.command=="demo")
        if args.command!="init":
            with closing(connect()) as db,db:
                bootstrap(db,args.command,args.argument)

