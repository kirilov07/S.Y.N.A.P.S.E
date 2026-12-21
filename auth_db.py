import hashlib
import hmac
import os
import sqlite3
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "users.db")


def init_auth_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                full_name TEXT,
                email TEXT UNIQUE,
                phone TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                twofa_enabled INTEGER DEFAULT 1,
                google_sub TEXT UNIQUE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        _migrate_if_needed(conn)
        normalize_all_phones(conn)
        _bootstrap_admin(conn)
        conn.commit()
    finally:
        conn.close()


def normalize_all_phones(conn: Optional[sqlite3.Connection] = None) -> None:
    own = conn is None
    if own:
        conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute("SELECT id, phone FROM users WHERE phone IS NOT NULL AND phone != ''").fetchall()
        for uid, phone in rows:
            norm = _normalize_phone(phone)
            if norm and norm != phone:
                conn.execute("UPDATE users SET phone=? WHERE id=?", (norm, uid))
        if own:
            conn.commit()
    finally:
        if own:
            conn.close()


def _bootstrap_admin(conn: sqlite3.Connection) -> None:
    admin_user = os.environ.get("SYNAPSE_ADMIN_USERNAME", "").strip()
    if not admin_user:
        return
    conn.execute(
        "UPDATE users SET is_admin=1 WHERE lower(username)=lower(?)",
        (admin_user,),
    )


def _column_exists(conn: sqlite3.Connection, column_name: str) -> bool:
    rows = conn.execute("PRAGMA table_info(users)").fetchall()
    return any(r[1] == column_name for r in rows)


def _migrate_if_needed(conn: sqlite3.Connection) -> None:
    migrations = [
        ("full_name", "ALTER TABLE users ADD COLUMN full_name TEXT"),
        ("email", "ALTER TABLE users ADD COLUMN email TEXT UNIQUE"),
        ("phone", "ALTER TABLE users ADD COLUMN phone TEXT UNIQUE"),
        ("twofa_enabled", "ALTER TABLE users ADD COLUMN twofa_enabled INTEGER DEFAULT 1"),
        ("google_sub", "ALTER TABLE users ADD COLUMN google_sub TEXT UNIQUE"),
        ("is_admin", "ALTER TABLE users ADD COLUMN is_admin INTEGER DEFAULT 0"),
    ]
    for col, sql in migrations:
        if not _column_exists(conn, col):
            try:
                conn.execute(sql)
            except sqlite3.OperationalError:
                # UNIQUE колони в някои sqlite версии може да fail-нат при ALTER;
                # fallback: без UNIQUE и валидираме на ниво приложение.
                if "UNIQUE" in sql:
                    conn.execute(sql.replace(" UNIQUE", ""))
                else:
                    raise


# Пароли: scrypt (бавен, устойчив на brute-force). Старите sha256 хешове
# ("salt$digest") още се приемат и се надграждат автоматично при вход.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2 ** 14, 8, 1


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    if salt is None:
        salt = os.urandom(16).hex()
    dk = hashlib.scrypt(
        password.encode("utf-8"), salt=bytes.fromhex(salt),
        n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    if not stored:
        return False
    try:
        if stored.startswith("scrypt$"):
            _, n, r, p, salt, digest = stored.split("$")
            dk = hashlib.scrypt(
                password.encode("utf-8"), salt=bytes.fromhex(salt),
                n=int(n), r=int(r), p=int(p), dklen=len(digest) // 2,
            )
            return hmac.compare_digest(dk.hex(), digest)
        # legacy: sha256(salt + password)
        salt, digest = stored.split("$", 1)
        legacy = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy, digest)
    except (ValueError, TypeError):
        return False


def password_needs_upgrade(stored: str) -> bool:
    return not (stored or "").startswith("scrypt$")


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _normalize_phone(phone: str) -> str:
    raw = "".join(ch for ch in phone if ch.isdigit() or ch == "+").strip()
    if not raw:
        return ""
    if raw.startswith("+"):
        return raw
    digits = raw.lstrip("0")
    if digits.startswith("359"):
        return "+" + digits
    # Български мобилен: 08xxxxxxxx → +3598xxxxxxxx
    if len(digits) == 9 and digits.startswith("8"):
        return "+359" + digits
    if len(digits) == 10 and digits.startswith("08"):
        return "+359" + digits[1:]
    return "+" + digits if not raw.startswith("0") else raw


def register_user(
    username: str,
    password: str,
    full_name: str = "",
    email: str = "",
    phone: str = "",
) -> tuple[bool, str]:
    username = username.strip()
    email = _normalize_email(email) if email else ""
    phone = _normalize_phone(phone) if phone else ""
    full_name = full_name.strip()
    if len(username) < 3:
        return False, "Потребителското име трябва да е поне 3 символа"
    if len(password) < 6:
        return False, "Паролата трябва да е поне 6 символа"
    if not full_name:
        return False, "Името е задължително"
    if not email and not phone:
        return False, "Нужен е email или телефон"

    conn = sqlite3.connect(DB_PATH)
    try:
        # Ръчна проверка за unique полета (работи независимо от DB schema миграции)
        if email:
            row = conn.execute("SELECT id FROM users WHERE lower(email)=?", (email,)).fetchone()
            if row:
                return False, "Този email вече се използва"
        if phone:
            row = conn.execute("SELECT id FROM users WHERE phone=?", (phone,)).fetchone()
            if row:
                return False, "Този телефон вече се използва"

        conn.execute(
            """
            INSERT INTO users(username, full_name, email, phone, password_hash, twofa_enabled)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (username, full_name, email or None, phone or None, _hash_password(password)),
        )
        conn.commit()
        return True, "OK"
    except sqlite3.IntegrityError:
        return False, "Потребител/Email/Телефон вече съществува"
    finally:
        conn.close()


def _get_user_by_identifier(conn: sqlite3.Connection, identifier: str):
    ident = identifier.strip()
    if not ident:
        return None
    email_norm = _normalize_email(ident)
    phone_norm = _normalize_phone(ident)
    row = conn.execute(
        """
        SELECT id, username, full_name, email, phone, password_hash, twofa_enabled, google_sub
        FROM users
        WHERE lower(username)=lower(?)
           OR lower(email)=?
           OR phone=?
        LIMIT 1
        """,
        (ident, email_norm, phone_norm),
    ).fetchone()
    if row or not phone_norm:
        return row
    # Fallback: match stored phones after normalization (e.g. 0878... in DB)
    for r in conn.execute(
        "SELECT id, username, full_name, email, phone, password_hash, twofa_enabled, google_sub FROM users WHERE phone IS NOT NULL"
    ).fetchall():
        if _normalize_phone(r[4] or "") == phone_norm:
            return r
    return None


def verify_user(identifier: str, password: str):
    conn = sqlite3.connect(DB_PATH)
    try:
        row = _get_user_by_identifier(conn, identifier)
        if not row:
            return None
        if not _verify_password(password, row[5]):
            return None
        if password_needs_upgrade(row[5]):
            conn.execute("UPDATE users SET password_hash=? WHERE id=?", (_hash_password(password), row[0]))
            conn.commit()
        return {
            "id": row[0],
            "username": row[1],
            "full_name": row[2],
            "email": row[3],
            "phone": row[4],
            "twofa_enabled": bool(row[6]),
            "google_sub": row[7],
        }
    finally:
        conn.close()


def get_user_by_id(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            """
            SELECT id, username, full_name, email, phone, twofa_enabled, google_sub, is_admin
            FROM users WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "username": row[1],
            "full_name": row[2],
            "email": row[3],
            "phone": row[4],
            "twofa_enabled": bool(row[5]),
            "google_sub": row[6],
            "is_admin": bool(row[7]) if len(row) > 7 else False,
        }
    finally:
        conn.close()


def is_user_admin(user_id: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute("SELECT is_admin FROM users WHERE id=?", (user_id,)).fetchone()
        return bool(row and row[0])
    finally:
        conn.close()


def list_users_admin() -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows = conn.execute(
            """
            SELECT id, username, full_name, email, phone, twofa_enabled, is_admin, google_sub, created_at
            FROM users ORDER BY id
            """
        ).fetchall()
        return [
            {
                "id": r[0],
                "username": r[1],
                "full_name": r[2],
                "email": r[3],
                "phone": r[4],
                "twofa_enabled": bool(r[5]),
                "is_admin": bool(r[6]),
                "google_sub": bool(r[7]),
                "created_at": r[8],
            }
            for r in rows
        ]
    finally:
        conn.close()


def count_admins() -> int:
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute("SELECT COUNT(*) FROM users WHERE is_admin=1").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def admin_update_user(
    target_user_id: int,
    actor_user_id: int,
    is_admin: Optional[bool] = None,
    twofa_enabled: Optional[bool] = None,
) -> tuple[bool, str]:
    if is_admin is None and twofa_enabled is None:
        return False, "Няма промени"

    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            "SELECT id, username, is_admin FROM users WHERE id=?",
            (target_user_id,),
        ).fetchone()
        if not row:
            return False, "Потребителят не е намерен"

        current_admin = bool(row[2])
        if is_admin is False and current_admin:
            admins = conn.execute("SELECT COUNT(*) FROM users WHERE is_admin=1").fetchone()[0]
            if admins <= 1:
                return False, "Не може да махнете последния admin"
            if target_user_id == actor_user_id:
                return False, "Не може да махнете admin правата от себе си"

        fields = []
        values = []
        if is_admin is not None:
            fields.append("is_admin=?")
            values.append(1 if is_admin else 0)
        if twofa_enabled is not None:
            fields.append("twofa_enabled=?")
            values.append(1 if twofa_enabled else 0)

        values.append(target_user_id)
        conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id=?", values)
        conn.commit()
        return True, "OK"
    finally:
        conn.close()


def get_user_phone_e164(user_id: int) -> str:
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute("SELECT phone FROM users WHERE id=?", (user_id,)).fetchone()
        if not row or not row[0]:
            return ""
        return _normalize_phone(row[0])
    finally:
        conn.close()


def get_or_create_google_user(google_sub: str, email: str, full_name: str):
    conn = sqlite3.connect(DB_PATH)
    try:
        row = conn.execute(
            """
            SELECT id, username, full_name, email, phone, twofa_enabled, google_sub
            FROM users WHERE google_sub = ? OR lower(email) = lower(?)
            LIMIT 1
            """,
            (google_sub, _normalize_email(email)),
        ).fetchone()
        if row:
            if not row[6]:
                conn.execute("UPDATE users SET google_sub=? WHERE id=?", (google_sub, row[0]))
                conn.commit()
            return get_user_by_id(row[0])

        base_username = (_normalize_email(email).split("@")[0] or "google_user").strip()
        username = base_username
        idx = 1
        while conn.execute("SELECT id FROM users WHERE lower(username)=lower(?)", (username,)).fetchone():
            idx += 1
            username = f"{base_username}{idx}"

        conn.execute(
            """
            INSERT INTO users(username, full_name, email, phone, password_hash, twofa_enabled, google_sub)
            VALUES (?, ?, ?, NULL, ?, 0, ?)
            """,
            (username, full_name.strip() or username, _normalize_email(email), _hash_password(os.urandom(16).hex()), google_sub),
        )
        conn.commit()
        user_id = conn.execute("SELECT id FROM users WHERE google_sub=?", (google_sub,)).fetchone()[0]
        return get_user_by_id(user_id)
    finally:
        conn.close()

