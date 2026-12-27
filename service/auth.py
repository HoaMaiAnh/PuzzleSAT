"""Đăng ký, đăng nhập: mật khẩu băm bằng scrypt + muối, phiên bằng token ngẫu nhiên (lưu dạng băm)."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import time

from fastapi import HTTPException

SESSION_SECONDS = 30 * 24 * 3600


def _tables(con: sqlite3.Connection) -> None:
    con.execute("CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY COLLATE NOCASE, salt BLOB, hash BLOB)")
    con.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, name TEXT, expires REAL)")


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _new_session(con: sqlite3.Connection, name: str) -> dict[str, str]:
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO sessions VALUES (?,?,?)", (_digest(token), name, time.time() + SESSION_SECONDS))
    return {"name": name, "token": token}


def register(con: sqlite3.Connection, name: str, password: str) -> dict[str, str]:
    _tables(con)
    salt = secrets.token_bytes(16)
    try:
        con.execute("INSERT INTO users VALUES (?,?,?)", (name, salt, _hash(password, salt)))
    except sqlite3.IntegrityError as e:
        raise HTTPException(409, "Tên đăng nhập đã có người dùng") from e
    return _new_session(con, name)


def login(con: sqlite3.Connection, name: str, password: str) -> dict[str, str]:
    _tables(con)
    row = con.execute("SELECT name, salt, hash FROM users WHERE name=?", (name,)).fetchone()
    if row is None or not hmac.compare_digest(_hash(password, row[1]), row[2]):
        raise HTTPException(401, "Sai tên đăng nhập hoặc mật khẩu")
    return _new_session(con, row[0])


def logout(con: sqlite3.Connection, token: str) -> None:
    _tables(con)
    con.execute("DELETE FROM sessions WHERE token=?", (_digest(token),))


def check_owner(con: sqlite3.Connection, player: str, token: str) -> str:
    """Tên đã đăng ký chỉ dùng được khi có phiên của chính tài khoản đó; tên khách dùng tự do."""
    _tables(con)
    user = con.execute("SELECT name FROM users WHERE name=?", (player,)).fetchone()
    if user is None:
        return player
    ok = con.execute("SELECT 1 FROM sessions WHERE token=? AND name=? AND expires>?",
                     (_digest(token), user[0], time.time())).fetchone()
    if ok is None:
        raise HTTPException(401, "Tên này đã đăng ký, hãy đăng nhập")
    return str(user[0])


def has_account(con: sqlite3.Connection, name: str) -> bool:
    _tables(con)
    return con.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone() is not None


def require_admin(con: sqlite3.Connection, token: str) -> str:
    """Quản trị viên là tài khoản có tên trong biến môi trường ``PUZZLESAT_ADMIN``."""
    _tables(con)
    row = con.execute("SELECT name FROM sessions WHERE token=? AND expires>?", (_digest(token), time.time())).fetchone()
    admin = os.environ.get("PUZZLESAT_ADMIN", "")
    if row is None or not admin or str(row[0]).lower() != admin.lower():
        raise HTTPException(403, "Chỉ quản trị viên được dùng chức năng này")
    return str(row[0])


def list_users(con: sqlite3.Connection, admin: str) -> list[dict[str, object]]:
    sql = ("SELECT u.name, (SELECT COUNT(*) FROM history h WHERE h.player=u.name), "
           "(SELECT COUNT(*) FROM sessions s WHERE s.name=u.name AND s.expires>?) FROM users u ORDER BY u.name")
    return [{"name": n, "games": g, "sessions": s, "admin": n == admin} for n, g, s in con.execute(sql, (time.time(),))]


def delete_user(con: sqlite3.Connection, name: str) -> None:
    for sql in ("DELETE FROM users WHERE name=?", "DELETE FROM sessions WHERE name=?", "DELETE FROM history WHERE player=?"):
        con.execute(sql, (name,))
