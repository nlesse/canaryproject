import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "canary.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        group_name TEXT,
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS canary_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        material_name TEXT NOT NULL,
        file_path TEXT NOT NULL,
        canary_code TEXT UNIQUE NOT NULL,
        file_size INTEGER,
        created_at TEXT,
        FOREIGN KEY(student_id) REFERENCES students(id)
    );
    CREATE TABLE IF NOT EXISTS leaks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        canary_code TEXT NOT NULL,
        found_source TEXT,
        detected_at TEXT,
        confidence REAL,
        raw_context TEXT
    );
    """)
    conn.commit()
    conn.close()


def add_student(full_name, email, group_name=""):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO students (full_name, email, group_name, created_at) VALUES (?,?,?,?)",
        (full_name, email, group_name, datetime.utcnow().isoformat()),
    )
    conn.commit()
    sid = c.lastrowid
    conn.close()
    return sid


def list_students():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM students ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_canary_file(student_id, material_name, file_path, canary_code, file_size):
    conn = get_conn()
    conn.execute(
        """INSERT INTO canary_files
           (student_id, material_name, file_path, canary_code, file_size, created_at)
           VALUES (?,?,?,?,?,?)""",
        (student_id, material_name, file_path, canary_code, file_size,
         datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()


def list_canary_files():
    conn = get_conn()
    rows = conn.execute("""
        SELECT cf.*, s.full_name, s.email
        FROM canary_files cf
        JOIN students s ON s.id = cf.student_id
        ORDER BY cf.id DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def find_canary(code):
    conn = get_conn()
    row = conn.execute("""
        SELECT cf.*, s.full_name, s.email
        FROM canary_files cf JOIN students s ON s.id=cf.student_id
        WHERE cf.canary_code=?
    """, (code,)).fetchone()
    conn.close()
    return dict(row) if row else None


def add_leak(canary_code, found_source, confidence, raw_context=""):
    conn = get_conn()
    conn.execute(
        "INSERT INTO leaks (canary_code, found_source, detected_at, confidence, raw_context) VALUES (?,?,?,?,?)",
        (canary_code, found_source, datetime.utcnow().isoformat(), confidence, raw_context),
    )
    conn.commit()
    conn.close()


def list_leaks():
    conn = get_conn()
    rows = conn.execute("""
        SELECT l.*, s.full_name, s.email, cf.material_name
        FROM leaks l
        LEFT JOIN canary_files cf ON cf.canary_code=l.canary_code
        LEFT JOIN students s ON s.id=cf.student_id
        ORDER BY l.id DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]