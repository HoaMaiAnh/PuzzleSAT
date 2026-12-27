"""Đăng ký, đăng nhập: mật khẩu băm bằng scrypt + muối, phiên bằng token ngẫu nhiên (lưu dạng băm)."""

from __future__ import annotations

import hashlib
import hmac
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
