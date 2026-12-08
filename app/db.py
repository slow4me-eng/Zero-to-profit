import sqlite3
from pathlib import Path
from datetime import datetime, timezone

# On Render this directory is backed by the service's persistent disk.
# Locally it remains a normal project-relative data directory.
DB = Path(__file__).resolve().parent.parent / "data" / "zero_to_profit.sqlite3"

def now():
    return datetime.now(timezone.utc).isoformat()

def conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=30000")
    return c

def backup_database(retain=7):
    """Create and verify a consistent SQLite snapshot on the persistent data disk."""
    if not DB.exists():
        return None
    backup_dir = DB.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = backup_dir / f"zero_to_profit_{stamp}.sqlite3"
    temporary = destination.with_suffix(".sqlite3.tmp")
    try:
        with sqlite3.connect(DB, timeout=30) as source:
            with sqlite3.connect(temporary, timeout=30) as target:
                source.backup(target)
                check = target.execute("PRAGMA integrity_check").fetchone()[0]
                if check != "ok":
                    raise sqlite3.DatabaseError(f"Backup integrity check failed: {check}")
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise
    backups = sorted(backup_dir.glob("zero_to_profit_*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in backups[max(1, int(retain)):]:
        old.unlink(missing_ok=True)
    return str(destination)


def backup_if_due(interval_hours=24):
    """Back up at most once per interval; failed backups remain visible to the worker."""
    with conn() as c:
        row = c.execute("SELECT value FROM meta WHERE key='last_backup_at'").fetchone()
    if row:
        try:
            last = datetime.fromisoformat(row["value"])
            if (datetime.now(timezone.utc) - last).total_seconds() < max(1, interval_hours) * 3600:
                return None
        except (TypeError, ValueError):
            pass
    path = backup_database()
    if path:
        meta("last_backup_at", now())
        meta("last_backup_path", path)
    return path


def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts TEXT, role TEXT, title TEXT, body TEXT);
        CREATE TABLE IF NOT EXISTS opportunities(id INTEGER PRIMARY KEY, ts TEXT, title TEXT, customer TEXT, problem TEXT, offer TEXT, first_step TEXT, score INTEGER, status TEXT DEFAULT 'new');
        CREATE TABLE IF NOT EXISTS experiments(id INTEGER PRIMARY KEY, ts TEXT, opportunity_id INTEGER, hypothesis TEXT, action TEXT, success_metric TEXT, outcome TEXT DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, amount REAL, note TEXT, verified INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS code_proposals(id INTEGER PRIMARY KEY, ts TEXT, title TEXT, rationale TEXT, patch TEXT, test_result TEXT DEFAULT 'not_run', status TEXT DEFAULT 'proposed');
        CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY, ts TEXT NOT NULL, category TEXT NOT NULL, content TEXT NOT NULL, importance INTEGER NOT NULL DEFAULT 5);
        CREATE INDEX IF NOT EXISTS idx_memory_category ON memory(category, id DESC);
        CREATE INDEX IF NOT EXISTS idx_opportunities_title ON opportunities(title COLLATE NOCASE);
        """)
        cols = {r["name"] for r in c.execute("PRAGMA table_info(ledger)")}
        if "reserve_delta" not in cols:
            c.execute("ALTER TABLE ledger ADD COLUMN reserve_delta REAL NOT NULL DEFAULT 0")
        if "reinvestment_delta" not in cols:
            c.execute("ALTER TABLE ledger ADD COLUMN reinvestment_delta REAL NOT NULL DEFAULT 0")
        c.execute("INSERT OR IGNORE INTO meta VALUES('status','starting')")
        c.execute("INSERT OR IGNORE INTO meta VALUES('cycles','0')")
        # One-time, chronological allocation of legacy verified ledger rows.
        # Old rows predate reserve/reinvestment columns and therefore contain
        # only zero deltas. Replay the same growth-first policy exactly once.
        migrated = c.execute("SELECT value FROM meta WHERE key='legacy_finance_migrated'").fetchone()
        if not migrated:
            reserve = 0.0
            growth = 0.0
            rows = c.execute("SELECT id,kind,amount,verified FROM ledger ORDER BY id ASC").fetchall()
            for row in rows:
                rd = 0.0
                gd = 0.0
                amount = round(float(row["amount"] or 0), 2)
                if row["verified"] and row["kind"] == "income" and amount > 0:
                    gd = amount
                    gap = max(0.0, RESERVE_TARGET_EUR - reserve)
                    if growth + gd >= gap:
                        rd = gap
                        gd -= rd
                elif row["verified"] and row["kind"] == "cost" and amount > 0:
                    # Historical spending is replayed against available growth
                    # funds only. Never manufacture a negative reserve balance.
                    gd = -min(growth, amount)
                reserve += rd
                growth += gd
                c.execute("UPDATE ledger SET reserve_delta=?,reinvestment_delta=? WHERE id=?",
                          (round(rd, 2), round(gd, 2), row["id"]))
            c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('legacy_finance_migrated','1')")
            c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('legacy_finance_migration_note',?)",
                      ("Historical verified ledger replayed chronologically; any legacy cost exceeding available growth capital was not allocated against the protected reserve.",))


        # Remove the old arbitrary €100 lock: all verified net capital remains
        # in the growth pool for the user's €20 first milestone and later compounding.
        unlocked = c.execute("SELECT value FROM meta WHERE key='legacy_reserve_unlocked'").fetchone()
        if not unlocked:
            c.execute("UPDATE ledger SET reinvestment_delta=reinvestment_delta+reserve_delta,reserve_delta=0")
            c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('legacy_reserve_unlocked','1')")

def event(role, title, body):
    with conn() as c:
        c.execute("INSERT INTO events(ts,role,title,body) VALUES(?,?,?,?)", (now(), role, title, body))

def meta(k, v):
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, str(v)))

def remember(category, content, importance=5):
    content = str(content or "").strip()
    if not content:
        return
    with conn() as c:
        exists = c.execute(
            "SELECT id FROM memory WHERE category=? AND content=? ORDER BY id DESC LIMIT 1",
            (str(category)[:80], content)
        ).fetchone()
        if exists:
            c.execute("UPDATE memory SET ts=?, importance=? WHERE id=?",
                      (now(), max(1, min(10, int(importance))), exists["id"]))
        else:
            c.execute("INSERT INTO memory(ts,category,content,importance) VALUES(?,?,?,?)",
                      (now(), str(category)[:80], content[:4000], max(1, min(10, int(importance)))))
        # Bound growth while retaining the most recent durable learning.
        c.execute("DELETE FROM memory WHERE id NOT IN (SELECT id FROM memory ORDER BY importance DESC,id DESC LIMIT 500)")

def add_opp(x):
    title = str(x.get("title", "Untitled")).strip()[:180]
    with conn() as c:
        existing = c.execute("SELECT id FROM opportunities WHERE title=? COLLATE NOCASE", (title,)).fetchone()
        if existing:
            return existing["id"]
        cur = c.execute("""INSERT INTO opportunities(ts,title,customer,problem,offer,first_step,score)
            VALUES(?,?,?,?,?,?,?)""",
            (now(), title, x.get("customer", ""), x.get("problem", ""),
             x.get("offer", ""), x.get("first_step", ""),
             max(1, min(10, int(x.get("score", 5))))))
        return cur.lastrowid

def add_experiment(opp_id, hypothesis, action, metric):
    with conn() as c:
        cur = c.execute(
            "INSERT INTO experiments(ts,opportunity_id,hypothesis,action,success_metric) VALUES(?,?,?,?,?)",
            (now(), opp_id, hypothesis, action, metric)
        )
        return cur.lastrowid

def update_experiment_outcome(experiment_id, outcome):
    with conn() as c:
        cur = c.execute("UPDATE experiments SET outcome=? WHERE id=?", (outcome, experiment_id))
        return cur.rowcount

RESERVE_TARGET_EUR = 0.0

def record_financial_entry(kind, amount, note, verified=False):
    amount = round(float(amount), 2)
    if kind not in ('income', 'cost') or amount <= 0:
        raise ValueError('Invalid financial entry')
    with conn() as c:
        reserve = c.execute('SELECT COALESCE(SUM(reserve_delta),0) n FROM ledger').fetchone()['n']
        reinvestment = c.execute('SELECT COALESCE(SUM(reinvestment_delta),0) n FROM ledger').fetchone()['n']
        reserve_delta = reinvestment_delta = 0.0
        if verified and kind == 'income':
            # Before the reserve is funded, all verified cash remains growth
            # capital. Once combined available capital reaches €100, lock
            # exactly €100 and leave any surplus available for reinvestment.
            reinvestment_delta = amount
            available_after_income = reinvestment + reinvestment_delta
            reserve_gap = max(0.0, RESERVE_TARGET_EUR - reserve)
            reserve_delta = reserve_gap if available_after_income >= reserve_gap else 0.0
            reinvestment_delta -= reserve_delta
        elif verified and kind == 'cost':
            # Before the reserve is full, spending may use the growth pool.
            # After it is full, only surplus reinvestment capital is spendable.
            if amount > reinvestment + 0.00001:
                raise ValueError('Insufficient growth/reinvestment funds; the protected reserve cannot be spent.')
            reinvestment_delta = -amount
        cur = c.execute('INSERT INTO ledger(ts,kind,amount,note,verified,reserve_delta,reinvestment_delta) VALUES(?,?,?,?,?,?,?)',
            (now(), kind, amount, str(note)[:1000], int(bool(verified)), reserve_delta, reinvestment_delta))
        return {'id': cur.lastrowid, 'reserve_delta': reserve_delta, 'reinvestment_delta': reinvestment_delta,
                'reserve_balance': reserve + reserve_delta, 'reinvestment_balance': reinvestment + reinvestment_delta}

def snapshot():
    with conn() as c:
        rows = lambda q: [dict(r) for r in c.execute(q)]
        m = {r["key"]: r["value"] for r in c.execute("SELECT * FROM meta")}
        income = c.execute("SELECT COALESCE(SUM(amount),0) n FROM ledger WHERE kind='income' AND verified=1").fetchone()["n"]
        costs = c.execute("SELECT COALESCE(SUM(amount),0) n FROM ledger WHERE kind='cost' AND verified=1").fetchone()["n"]
        reserve = c.execute("SELECT COALESCE(SUM(reserve_delta),0) n FROM ledger").fetchone()["n"]
        reinvestment = c.execute("SELECT COALESCE(SUM(reinvestment_delta),0) n FROM ledger").fetchone()["n"]
        return {
            "meta": m, "income": income, "costs": costs, "net": income-costs,
            "reserve_target": RESERVE_TARGET_EUR, "reserve_balance": reserve,
            "reinvestment_balance": reinvestment,
            "events": rows("SELECT * FROM events ORDER BY id DESC LIMIT 40"),
            "opportunities": rows("SELECT * FROM opportunities ORDER BY score DESC,id DESC LIMIT 40"),
            "experiments": rows("SELECT * FROM experiments ORDER BY id DESC LIMIT 40"),
            "ledger": rows("SELECT * FROM ledger ORDER BY id DESC LIMIT 30"),
            "code_proposals": rows("SELECT * FROM code_proposals ORDER BY id DESC LIMIT 10"),
            "memory": rows("SELECT * FROM memory ORDER BY importance DESC,id DESC LIMIT 40")
        }
