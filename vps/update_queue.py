"""Durable, content-addressed checkpoints for existing knowledge update files."""
import hashlib
import json
import sqlite3

MAX_ATTEMPTS = 3

def schema(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS applied_knowledge_updates (
        name TEXT PRIMARY KEY, applied TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS knowledge_update_checkpoints (
        name TEXT NOT NULL, digest TEXT NOT NULL,
        status TEXT NOT NULL, attempts INTEGER NOT NULL,
        checked TEXT NOT NULL, error TEXT,
        PRIMARY KEY(name,digest)
    );
    CREATE INDEX IF NOT EXISTS knowledge_update_digest_idx
        ON knowledge_update_checkpoints(digest,status);
    """)

def apply_updates(c, reg, paths, ingest, now, max_attempts=MAX_ATTEMPTS):
    """Commit each file and its checkpoint together; isolate invalid inputs.

    Legacy applied filenames are retained. Their historical bytes are unknown:
    record the currently observed hash, but never silently replay the file.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    schema(c)
    results = {}
    for path in sorted(paths, key=lambda p: p.name):
        name = path.name
        try:
            if path.is_symlink():
                raise OSError("symlink update refused")
            raw = path.read_bytes()
        except OSError as exc:
            # No bytes means no trustworthy content hash. Retry on next cycle.
            results[name] = "unreadable"
            print("Knowledge update unreadable:", name, type(exc).__name__)
            continue
        digest = hashlib.sha256(raw).hexdigest()
        with c:
            c.execute("BEGIN IMMEDIATE")
            old = c.execute(
                "SELECT status,attempts FROM knowledge_update_checkpoints WHERE name=? AND digest=?",
                (name,digest)).fetchone()
            if old and old[0] != "failed":
                results[name] = old[0]
                continue
            def record(status, attempts, error=None):
                c.execute("""INSERT INTO knowledge_update_checkpoints
                    (name,digest,status,attempts,checked,error) VALUES(?,?,?,?,?,?)
                    ON CONFLICT(name,digest) DO UPDATE SET status=excluded.status,
                    attempts=excluded.attempts,checked=excluded.checked,error=excluded.error""",
                    (name,digest,status,attempts,now(),error))
                results[name] = status
            already = c.execute("SELECT 1 FROM applied_knowledge_updates WHERE name=?",(name,)).fetchone()
            if already:
                known = c.execute("SELECT 1 FROM knowledge_update_checkpoints WHERE name=? AND status IN ('applied','duplicate','legacy_observed')",(name,)).fetchone()
                record("conflict" if known else "legacy_observed",0,
                       "Applied filename changed; explicit review required" if known else
                       "Historical applied bytes unavailable; observed hash only")
                continue
            same = c.execute("SELECT 1 FROM knowledge_update_checkpoints WHERE digest=? AND status='applied'",(digest,)).fetchone()
            if same:
                c.execute("INSERT INTO applied_knowledge_updates VALUES(?,?)",(name,now()))
                record("duplicate",0)
                continue
            attempts = (old[1] if old else 0) + 1
            c.execute("SAVEPOINT knowledge_file")
            try:
                payload = json.loads(raw.decode("utf-8"))
                if not isinstance(payload,dict):
                    raise ValueError("update must be an object")
                ingest(c,reg,payload,commit=False)
            except (ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError,sqlite3.IntegrityError) as exc:
                c.execute("ROLLBACK TO knowledge_file")
                c.execute("RELEASE knowledge_file")
                record("quarantined" if attempts >= max_attempts else "failed",
                       attempts, f"{type(exc).__name__}: {exc}"[:500])
                print("Knowledge update isolated:", name, results[name])
                continue
            c.execute("RELEASE knowledge_file")
            c.execute("INSERT INTO applied_knowledge_updates VALUES(?,?)",(name,now()))
            record("applied",attempts)
    return results
