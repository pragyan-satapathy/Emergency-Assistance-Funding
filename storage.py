"""SQLite connection and sample data."""

import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from mcp.server.fastmcp.exceptions import ToolError


def db_path():
    return Path(os.environ.get("BONTERRA_DB", Path(__file__).with_name("data.sqlite3")))


@contextmanager
def database(write=False):
    path = db_path()
    if not path.exists():
        raise ToolError("Database missing. Run: python server.py reset")
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        if write:
            db.commit()
    except Exception:
        if write:
            db.rollback()
        raise
    finally:
        db.close()


def reset():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript("""
            DROP TABLE IF EXISTS payments;
            DROP TABLE IF EXISTS requests;
            DROP TABLE IF EXISTS staff;
            DROP TABLE IF EXISTS participants;
            DROP TABLE IF EXISTS funds;
            DROP TABLE IF EXISTS nonprofits;
            CREATE TABLE nonprofits(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE staff(id TEXT PRIMARY KEY, nonprofit_id INTEGER NOT NULL REFERENCES nonprofits,
                role TEXT NOT NULL CHECK(role IN ('case_worker', 'manager', 'finance')));
            CREATE TABLE participants(id INTEGER PRIMARY KEY, nonprofit_id INTEGER NOT NULL REFERENCES nonprofits,
                name TEXT NOT NULL, UNIQUE(id, nonprofit_id));
            CREATE TABLE funds(id INTEGER PRIMARY KEY, nonprofit_id INTEGER NOT NULL REFERENCES nonprofits,
                name TEXT NOT NULL, allocation_cents INTEGER NOT NULL CHECK(allocation_cents > 0),
                UNIQUE(id, nonprofit_id));
            CREATE TABLE requests(id INTEGER PRIMARY KEY, nonprofit_id INTEGER NOT NULL REFERENCES nonprofits,
                participant_id INTEGER NOT NULL, fund_id INTEGER NOT NULL, purpose TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
                status TEXT NOT NULL CHECK(status IN ('Pending', 'Approved', 'Rejected', 'Paid')),
                FOREIGN KEY(participant_id, nonprofit_id) REFERENCES participants(id, nonprofit_id),
                FOREIGN KEY(fund_id, nonprofit_id) REFERENCES funds(id, nonprofit_id));
            CREATE TABLE payments(request_id INTEGER PRIMARY KEY REFERENCES requests(id), paid_at TEXT NOT NULL);
        """)
        db.executemany("INSERT INTO nonprofits VALUES (?, ?)", [(1, "Community Bridge"), (2, "Harbor Aid")])
        db.executemany("INSERT INTO staff VALUES (?, ?, ?)", [
            (f"{role}_{suffix}", nonprofit, role)
            for nonprofit, suffix in [(1, "a"), (2, "b")]
            for role in ("case_worker", "manager", "finance")
        ])
        db.executemany("INSERT INTO participants VALUES (?, ?, ?)", [
            (1, 1, "Alex Rivera"), (2, 1, "Sam Lee"),
            (3, 2, "Jordan Kim"), (4, 2, "Taylor Reed")
        ])
        db.executemany("INSERT INTO funds VALUES (?, ?, ?, ?)", [
            (1, 1, "Emergency Fund", 1_000_000), (2, 1, "Transport Fund", 100_000),
            (3, 2, "Emergency Fund", 500_000), (4, 2, "Housing Fund", 200_000)
        ])
