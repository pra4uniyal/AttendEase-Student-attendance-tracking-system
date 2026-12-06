"""
db.py
SQLite database layer for the Student Attendance Tracking System.

Responsibilities:
  * Open connections to the SQLite database file (attendance.db)
  * Create the tables (admins, students, attendance) on first run
  * Hash / verify admin passwords
  * Insert sample admin + student + attendance data so the app can be
    tested immediately

SQLite ships with Python, so nothing extra needs to be installed.
"""

import hashlib
import os
import random
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta

# The database file is created next to this script.
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "attendance.db")

# Default administrator account (change it after the first login if you like)
DEFAULT_ADMIN_USER = "admin"
DEFAULT_ADMIN_PASS = "admin123"


# ----------------------------------------------------------------------
# Connection helpers
# ----------------------------------------------------------------------
def get_connection():
    """Open a new connection. Rows can be read like dicts: row["name"]."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # enforce ON DELETE CASCADE
    return conn


@contextmanager
def get_cursor(commit=False):
    """
    Context manager that yields a cursor and always closes the connection.

        with get_cursor(commit=True) as cur:
            cur.execute(...)

    On any sqlite3.Error the transaction is rolled back and the error is
    re-raised so the GUI can show a friendly message.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        yield cur
        if commit:
            conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()


# ----------------------------------------------------------------------
# Password helpers
# ----------------------------------------------------------------------
def hash_password(password, salt=None):
    """Return 'salt$hash' using PBKDF2-HMAC-SHA256 (never store plain text)."""
    salt = salt or secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return f"{salt}${digest}"


def _check_password(password, stored):
    salt, _ = stored.split("$", 1)
    return secrets.compare_digest(hash_password(password, salt), stored)


def verify_admin(username, password):
    """Return True if the username/password pair is a valid admin login."""
    with get_cursor() as cur:
        cur.execute("SELECT password_hash FROM admins WHERE username = ?", (username.strip(),))
        row = cur.fetchone()
    return bool(row) and _check_password(password, row["password_hash"])


# ----------------------------------------------------------------------
# Schema + sample data
# ----------------------------------------------------------------------
def init_db():
    """Create tables if needed and seed sample data on the very first run."""
    with get_cursor(commit=True) as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT NOT NULL UNIQUE,
                name    TEXT NOT NULL,
                course  TEXT NOT NULL,
                year    INTEGER NOT NULL,
                email   TEXT,
                phone   TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                date       TEXT NOT NULL,                       -- YYYY-MM-DD
                status     TEXT NOT NULL CHECK (status IN ('Present', 'Absent')),
                UNIQUE (student_id, date),                      -- one mark per day
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
        """)

        # Default admin
        cur.execute("SELECT COUNT(*) FROM admins")
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
                (DEFAULT_ADMIN_USER, hash_password(DEFAULT_ADMIN_PASS)),
            )

        # Sample students + past attendance (only if the table is empty)
        cur.execute("SELECT COUNT(*) FROM students")
        if cur.fetchone()[0] == 0:
            _seed_sample_data(cur)


def _seed_sample_data(cur):
    """Insert 12 sample students and ~3 weeks of past attendance."""
    sample_students = [
        ("CS2024001", "Aarav Sharma",   "B.Tech CSE", 2, "aarav.sharma@example.com",   "9876500001"),
        ("CS2024002", "Priya Verma",    "B.Tech CSE", 2, "priya.verma@example.com",    "9876500002"),
        ("CS2024003", "Rohan Gupta",    "B.Tech CSE", 2, "rohan.gupta@example.com",    "9876500003"),
        ("CS2024004", "Sneha Singh",    "B.Tech CSE", 2, "sneha.singh@example.com",    "9876500004"),
        ("IT2024001", "Kabir Mehta",    "B.Tech IT",  2, "kabir.mehta@example.com",    "9876500005"),
        ("IT2024002", "Ananya Joshi",   "B.Tech IT",  2, "ananya.joshi@example.com",   "9876500006"),
        ("IT2024003", "Vikram Yadav",   "B.Tech IT",  2, "vikram.yadav@example.com",   "9876500007"),
        ("EC2024001", "Meera Nair",     "B.Tech ECE", 2, "meera.nair@example.com",     "9876500008"),
        ("EC2024002", "Arjun Reddy",    "B.Tech ECE", 2, "arjun.reddy@example.com",    "9876500009"),
        ("BC2024001", "Isha Kapoor",    "BCA",        2, "isha.kapoor@example.com",    "9876500010"),
        ("BC2024002", "Devansh Patel",  "BCA",        2, "devansh.patel@example.com",  "9876500011"),
        ("BC2024003", "Neha Agarwal",   "BCA",        2, "neha.agarwal@example.com",   "9876500012"),
    ]
    cur.executemany(
        "INSERT INTO students (roll_no, name, course, year, email, phone) VALUES (?,?,?,?,?,?)",
        sample_students,
    )

    # Each student gets a different "attendance habit" so reports look varied.
    rng = random.Random(42)  # fixed seed -> same demo data every time
    cur.execute("SELECT id FROM students ORDER BY id")
    ids = [r[0] for r in cur.fetchall()]
    habits = [0.95, 0.90, 0.80, 0.65, 0.92, 0.85, 0.70, 0.98, 0.78, 0.88, 0.60, 0.82]

    today = date.today()
    for days_back in range(1, 22):          # last 21 days, today left unmarked
        day = today - timedelta(days=days_back)
        if day.weekday() >= 5:              # skip Saturday/Sunday
            continue
        for sid, habit in zip(ids, habits):
            status = "Present" if rng.random() < habit else "Absent"
            cur.execute(
                "INSERT INTO attendance (student_id, date, status) VALUES (?,?,?)",
                (sid, day.isoformat(), status),
            )


if __name__ == "__main__":
    init_db()
    print(f"Database ready at: {DB_PATH}")
