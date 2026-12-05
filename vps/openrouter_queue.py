"""Persistent request accounting; reserve before every inference attempt."""
import sqlite3
import datetime
import hashlib

LIMITS = {"document": 650, "synthesis": 200, "verification": 100, "reserve": 50}

def initialize(db):
    db.execute("CREATE TABLE IF NOT EXISTS ai_budget(day TEXT, purpose TEXT, used INTEGER NOT NULL, PRIMARY KEY(day,purpose))")
    db.execute("CREATE TABLE IF NOT EXISTS ai_processed(digest TEXT PRIMARY KEY, result TEXT NOT NULL)")
    db.commit()

def reserve(db, purpose):
    if purpose not in LIMITS:
        raise ValueError("Unknown purpose")
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    with db:
        db.execute("INSERT OR IGNORE INTO ai_budget VALUES(?,?,0)", (day,purpose))
        cursor = db.execute("UPDATE ai_budget SET used=used+1 WHERE day=? AND purpose=? AND used<? AND (SELECT COALESCE(SUM(used),0) FROM ai_budget WHERE day=?)<1000", (day,purpose,LIMITS[purpose],day))
        return cursor.rowcount == 1

def digest(text, task_version):
    return hashlib.sha256((task_version + "\\0" + text).encode("utf-8")).hexdigest()

def lookup(db, key):
    row = db.execute("SELECT result FROM ai_processed WHERE digest=?", (key,)).fetchone()
    return row[0] if row else None

def store(db, key, result):
    with db:
        db.execute("INSERT OR IGNORE INTO ai_processed VALUES(?,?)", (key,result))
