"""Optional session authentication and CSRF for the web tier."""

from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from contextlib import closing


def _connect(path="burnwatch_users.sqlite3"):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path="burnwatch_users.sqlite3"):
    with closing(_connect(path)) as conn, conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, created REAL)"
        )


def _hash(password: str, salt: bytes) -> str:
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt,
                            n=2 ** 14, r=8, p=1, dklen=32)
    return digest.hex()


def add_user(username: str, password: str, path="burnwatch_users.sqlite3") -> None:
    init_db(path)
    salt = os.urandom(16)
    stored = salt.hex() + "$" + _hash(password, salt)
    with closing(_connect(path)) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO users (username, password_hash, created) "
                     "VALUES (?, ?, strftime('%s','now'))", (username, stored))


def verify(username: str, password: str, path="burnwatch_users.sqlite3") -> bool:
    init_db(path)
    with closing(_connect(path)) as conn, conn:
        row = conn.execute("SELECT password_hash FROM users WHERE username=?",
                           (username,)).fetchone()
    if row is None:
        return False
    try:
        salt_hex, expected = row["password_hash"].split("$", 1)
        salt = bytes.fromhex(salt_hex)
        actual = _hash(password, salt)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Manage Burnwatch users")
    parser.add_argument("username")
    parser.add_argument("password")
    parser.add_argument("--db", default=os.environ.get("BURNWATCH_USERS_DB", "burnwatch_users.sqlite3"))
    args = parser.parse_args()
    add_user(args.username, args.password, args.db)
    print(f"user {args.username!r} written to {args.db}")
