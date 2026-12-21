"""Auth audit: login events, SMS delivery log, active sessions (admin)."""
import json
import os
import sqlite3
import time
from typing import Any, Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "users.db")


def init_auth_audit_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                event_type TEXT NOT NULL,
                ip TEXT,
                user_agent TEXT,
                details TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_key TEXT NOT NULL,
                ip TEXT,
                user_agent TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                last_seen DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_auth_events_created ON auth_events(created_at DESC)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_user_sessions_user ON user_sessions(user_id)"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS revoked_sessions (
                session_key TEXT PRIMARY KEY,
                user_id INTEGER,
                revoked_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def log_auth_event(
    event_type: str,
    user_id: Optional[int] = None,
    ip: str = "",
    user_agent: str = "",
    details: Optional[dict] = None,
) -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            """
            INSERT INTO auth_events(user_id, event_type, ip, user_agent, details)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, event_type, ip or None, (user_agent or "")[:512], json.dumps(details or {}, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()


def upsert_user_session(
    user_id: int,
    session_key: str,
    ip: str = "",
    user_agent: str = "",
) -> None:
    if not session_key:
        return
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT id FROM user_sessions WHERE session_key=? AND user_id=?",
            (session_key, user_id),
        ).fetchone()
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        if row:
            conn.execute(
                "UPDATE user_sessions SET last_seen=?, ip=?, user_agent=? WHERE id=?",
                (now, ip or None, (user_agent or "")[:512], row[0]),
            )
        else:
            conn.execute(
                """
                INSERT INTO user_sessions(user_id, session_key, ip, user_agent, last_seen)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, session_key, ip or None, (user_agent or "")[:512], now),
            )
        conn.commit()
    finally:
        conn.close()


def list_auth_events(limit: int = 80) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            """
            SELECT e.id, e.user_id, u.username, e.event_type, e.ip, e.user_agent, e.details, e.created_at
            FROM auth_events e
            LEFT JOIN users u ON u.id = e.user_id
            ORDER BY e.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        out = []
        for r in rows:
            details = {}
            if r[6]:
                try:
                    details = json.loads(r[6])
                except json.JSONDecodeError:
                    details = {"raw": r[6]}
            out.append(
                {
                    "id": r[0],
                    "user_id": r[1],
                    "username": r[2],
                    "event_type": r[3],
                    "ip": r[4],
                    "user_agent": r[5],
                    "details": details,
                    "created_at": r[7],
                }
            )
        return out
    finally:
        conn.close()


def is_session_revoked(session_key: str) -> bool:
    if not session_key:
        return False
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT 1 FROM revoked_sessions WHERE session_key=?",
            (session_key,),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def _revoke_session_key(conn: sqlite3.Connection, session_key: str, user_id: Optional[int] = None) -> None:
    conn.execute(
        """
        INSERT OR IGNORE INTO revoked_sessions(session_key, user_id)
        VALUES (?, ?)
        """,
        (session_key, user_id),
    )
    conn.execute("DELETE FROM user_sessions WHERE session_key=?", (session_key,))


def revoke_session_by_id(session_row_id: int) -> tuple[bool, str, Optional[str]]:
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT session_key, user_id FROM user_sessions WHERE id=?",
            (session_row_id,),
        ).fetchone()
        if not row:
            return False, "Сесията не е намерена", None
        _revoke_session_key(conn, row[0], row[1])
        conn.commit()
        return True, "OK", row[0]
    finally:
        conn.close()


def revoke_all_sessions_for_user(
    user_id: int,
    except_session_key: Optional[str] = None,
) -> int:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT session_key FROM user_sessions WHERE user_id=?",
            (user_id,),
        ).fetchall()
        count = 0
        for (sk,) in rows:
            if except_session_key and sk == except_session_key:
                continue
            _revoke_session_key(conn, sk, user_id)
            count += 1
        conn.commit()
        return count
    finally:
        conn.close()


def list_user_sessions(limit: int = 50) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            """
            SELECT s.id, s.user_id, u.username, s.session_key, s.ip, s.user_agent, s.created_at, s.last_seen
            FROM user_sessions s
            JOIN users u ON u.id = s.user_id
            ORDER BY s.last_seen DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            {
                "id": r[0],
                "user_id": r[1],
                "username": r[2],
                "session_key": r[3],
                "ip": r[4],
                "user_agent": r[5],
                "created_at": r[6],
                "last_seen": r[7],
            }
            for r in rows
        ]
    finally:
        conn.close()
