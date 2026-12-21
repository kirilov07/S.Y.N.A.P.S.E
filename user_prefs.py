"""
user_prefs.py — профил, персонални имена на аромати, шаблони за сценарии.
"""

import json
import os
import sqlite3
from typing import Any, Optional

from auth_db import DB_PATH, _hash_password, _normalize_phone, _verify_password, get_user_by_id

DEFAULT_AROMA_NAMES = {
    1: "Lavender",
    2: "Lemon",
    3: "Frankincense",
    4: "Peppermint",
    5: "Rose",
    6: "Eucalyptus",
    7: "Grapefruit",
    8: "Cinnamon",
}


def init_user_prefs_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        for col, sql in [
            ("bio", "ALTER TABLE users ADD COLUMN bio TEXT"),
            ("gender", "ALTER TABLE users ADD COLUMN gender TEXT"),
            ("hobbies", "ALTER TABLE users ADD COLUMN hobbies TEXT"),
        ]:
            rows = conn.execute("PRAGMA table_info(users)").fetchall()
            if not any(r[1] == col for r in rows):
                conn.execute(sql)

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_aroma_labels (
                user_id INTEGER NOT NULL,
                diffuser_id INTEGER NOT NULL,
                custom_name TEXT NOT NULL,
                PRIMARY KEY (user_id, diffuser_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scenario_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                steps_json TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def get_profile(user_id: int) -> Optional[dict]:
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            """
            SELECT id, username, full_name, email, phone, bio, gender, hobbies, google_sub
            FROM users WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        if not row:
            return None
        hobbies = []
        if row[7]:
            try:
                hobbies = json.loads(row[7])
                if not isinstance(hobbies, list):
                    hobbies = [str(hobbies)]
            except json.JSONDecodeError:
                hobbies = [h.strip() for h in row[7].split(",") if h.strip()]
        return {
            "id": row[0],
            "username": row[1],
            "full_name": row[2] or "",
            "email": row[3] or "",
            "phone": row[4] or "",
            "bio": row[5] or "",
            "gender": row[6] or "",
            "hobbies": hobbies,
            "has_google": bool(row[8]),
        }
    finally:
        conn.close()


def update_profile(
    user_id: int,
    full_name: Optional[str] = None,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    bio: Optional[str] = None,
    gender: Optional[str] = None,
    hobbies: Optional[list] = None,
) -> tuple[bool, str]:
    conn = sqlite3.connect(DB_PATH)
    try:
        if email is not None and email.strip():
            e = email.strip().lower()
            clash = conn.execute(
                "SELECT id FROM users WHERE lower(email)=? AND id!=?",
                (e, user_id),
            ).fetchone()
            if clash:
                return False, "Този email вече се използва"
        if phone is not None and phone.strip():
            p = _normalize_phone(phone)
            clash = conn.execute(
                "SELECT id FROM users WHERE phone=? AND id!=?",
                (p, user_id),
            ).fetchone()
            if clash:
                return False, "Този телефон вече се използва"

        fields = []
        values = []
        if full_name is not None:
            fields.append("full_name=?")
            values.append(full_name.strip())
        if email is not None:
            fields.append("email=?")
            values.append(email.strip().lower() or None)
        if phone is not None:
            p = _normalize_phone(phone) if phone.strip() else None
            fields.append("phone=?")
            values.append(p)
        if bio is not None:
            fields.append("bio=?")
            values.append(bio.strip())
        if gender is not None:
            fields.append("gender=?")
            values.append(gender.strip() or None)
        if hobbies is not None:
            fields.append("hobbies=?")
            values.append(json.dumps(hobbies, ensure_ascii=False))

        if not fields:
            return True, "OK"
        values.append(user_id)
        conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id=?", values)
        conn.commit()
        return True, "OK"
    finally:
        conn.close()


def change_password(user_id: int, current: str, new: str, allow_google_set: bool = False) -> tuple[bool, str]:
    if len(new) < 6:
        return False, "Новата парола трябва да е поне 6 символа"
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT password_hash, google_sub FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        if not row:
            return False, "Потребителят не е намерен"
        stored_hash, google_sub = row[0], row[1]
        if current:
            if not _verify_password(current, stored_hash):
                return False, "Текущата парола е грешна"
        elif not (allow_google_set and google_sub):
            return False, "Въведете текущата парола"

        conn.execute(
            "UPDATE users SET password_hash=? WHERE id=?",
            (_hash_password(new), user_id),
        )
        conn.commit()
        return True, "OK"
    finally:
        conn.close()


def get_aroma_labels(user_id: int) -> dict[int, str]:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT diffuser_id, custom_name FROM user_aroma_labels WHERE user_id=?",
            (user_id,),
        ).fetchall()
        return {int(r[0]): r[1] for r in rows}
    finally:
        conn.close()


def get_aroma_map(user_id: int) -> dict[int, str]:
    """Пълна карта 1-8: default + custom."""
    custom = get_aroma_labels(user_id)
    result = {}
    for i in range(1, 9):
        result[i] = custom.get(i) or DEFAULT_AROMA_NAMES.get(i, f"Diffuser {i}")
    return result


def set_aroma_label(user_id: int, diffuser_id: int, custom_name: Optional[str]) -> tuple[bool, str]:
    if diffuser_id < 1 or diffuser_id > 8:
        return False, "Невалиден дифузер"
    name = (custom_name or "").strip()
    default = DEFAULT_AROMA_NAMES.get(diffuser_id, "")
    conn = sqlite3.connect(DB_PATH)
    try:
        if not name or name == default:
            conn.execute(
                "DELETE FROM user_aroma_labels WHERE user_id=? AND diffuser_id=?",
                (user_id, diffuser_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO user_aroma_labels(user_id, diffuser_id, custom_name)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, diffuser_id) DO UPDATE SET custom_name=excluded.custom_name
                """,
                (user_id, diffuser_id, name),
            )
        conn.commit()
        return True, "OK"
    finally:
        conn.close()


def list_scenario_templates(user_id: int) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            """
            SELECT id, name, steps_json, created_at
            FROM scenario_templates WHERE user_id=? ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()
        out = []
        for r in rows:
            try:
                steps = json.loads(r[2])
            except json.JSONDecodeError:
                steps = []
            out.append({"id": r[0], "name": r[1], "steps": steps, "created_at": r[3]})
        return out
    finally:
        conn.close()


def save_scenario_template(user_id: int, name: str, steps: list) -> tuple[bool, str, Optional[int]]:
    name = name.strip()
    if not name:
        return False, "Името на шаблона е задължително", None
    if not steps:
        return False, "Шаблонът е празен", None
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(
            """
            INSERT INTO scenario_templates(user_id, name, steps_json)
            VALUES (?, ?, ?)
            """,
            (user_id, name, json.dumps(steps, ensure_ascii=False)),
        )
        conn.commit()
        return True, "OK", cur.lastrowid
    finally:
        conn.close()


def delete_scenario_template(user_id: int, template_id: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.execute(
            "DELETE FROM scenario_templates WHERE id=? AND user_id=?",
            (template_id, user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()
