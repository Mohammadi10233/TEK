# -*- coding: utf-8 -*-
"""لایه دیتابیس SQLite بات نیما تکیدو — Thread-safe."""
import json
import os
import sqlite3
import threading
import time

from levels import level_for_points

_lock = threading.RLock()
_conn: sqlite3.Connection = None


def init(db_path: str):
    """اتصال به دیتابیس و ساخت جداول."""
    global _conn
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    _conn = sqlite3.connect(db_path, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    with _lock:
        _conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            name TEXT DEFAULT '',
            username TEXT DEFAULT '',
            takido INTEGER DEFAULT 0,
            points INTEGER DEFAULT 0,
            wins INTEGER DEFAULT 0,
            losses INTEGER DEFAULT 0,
            is_jailed INTEGER DEFAULT 0,
            blocked_until INTEGER DEFAULT 0,
            last_release_req TEXT DEFAULT '',
            last_group INTEGER DEFAULT 0,
            created_at INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS cooldowns (
            user_id INTEGER,
            cmd TEXT,
            until INTEGER,
            PRIMARY KEY (user_id, cmd)
        );
        CREATE TABLE IF NOT EXISTS states (
            user_id INTEGER PRIMARY KEY,
            kind TEXT,
            payload TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT DEFAULT ''
        );
        """)
        _conn.commit()


# ---------- کاربران ----------

def ensure_user(uid: int, name: str = "", username: str = "", group_id: int = 0):
    with _lock:
        row = _conn.execute("SELECT id FROM users WHERE id=?", (uid,)).fetchone()
        now = int(time.time())
        if row is None:
            _conn.execute(
                "INSERT INTO users (id, name, username, last_group, created_at) VALUES (?,?,?,?,?)",
                (uid, name or "", username or "", group_id or 0, now))
        else:
            if name or username:
                _conn.execute(
                    "UPDATE users SET name=CASE WHEN ?<>'' THEN ? ELSE name END, "
                    "username=CASE WHEN ?<>'' THEN ? ELSE username END WHERE id=?",
                    (name or "", name or "", username or "", username or "", uid))
            if group_id:
                _conn.execute("UPDATE users SET last_group=? WHERE id=?", (group_id, uid))
        _conn.commit()


def get_user(uid: int):
    with _lock:
        row = _conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return dict(row) if row else None


def _add(uid: int, field: str, amount: int) -> int:
    with _lock:
        _conn.execute(f"UPDATE users SET {field} = MAX(0, {field} + ?) WHERE id=?", (amount, uid))
        _conn.commit()
        row = _conn.execute(f"SELECT {field} FROM users WHERE id=?", (uid,)).fetchone()
        return row[0] if row else 0


def add_takido(uid: int, amount: int) -> int:
    return _add(uid, "takido", amount)


def add_points(uid: int, amount: int):
    """امتیاز اضافه می‌کند و (امتیاز جدید، سطح جدید) را برمی‌گرداند."""
    pts = _add(uid, "points", amount)
    return pts, level_for_points(pts)


def add_win(uid: int):
    _add(uid, "wins", 1)


def add_loss(uid: int):
    _add(uid, "losses", 1)


def set_jail(uid: int, jailed: bool):
    with _lock:
        _conn.execute("UPDATE users SET is_jailed=? WHERE id=?", (1 if jailed else 0, uid))
        _conn.commit()


def block_user(uid: int, until_ts: int):
    with _lock:
        _conn.execute("UPDATE users SET blocked_until=? WHERE id=?", (int(until_ts), uid))
        _conn.commit()


def is_blocked(uid: int) -> bool:
    with _lock:
        row = _conn.execute("SELECT blocked_until FROM users WHERE id=?", (uid,)).fetchone()
        return bool(row and row[0] and row[0] > time.time())


def release_all(uid: int):
    """آزادسازی از همه مجازات‌ها (مسدودی + زندان)."""
    with _lock:
        _conn.execute("UPDATE users SET blocked_until=0, is_jailed=0 WHERE id=?", (uid,))
        _conn.commit()


def set_last_release_date(uid: int, date_str: str):
    with _lock:
        _conn.execute("UPDATE users SET last_release_req=? WHERE id=?", (date_str, uid))
        _conn.commit()


def reset_user(uid: int):
    """ریست کامل کاربر."""
    with _lock:
        _conn.execute(
            "UPDATE users SET takido=0, points=0, wins=0, losses=0, is_jailed=0, "
            "blocked_until=0, last_release_req='' WHERE id=?", (uid,))
        _conn.execute("DELETE FROM cooldowns WHERE user_id=?", (uid,))
        _conn.commit()


def list_by(predicate_field: str):
    """لیست مسدودها یا زندانی‌ها."""
    with _lock:
        if predicate_field == "blocked":
            rows = _conn.execute(
                "SELECT id, name, blocked_until FROM users WHERE blocked_until > ?",
                (int(time.time()),)).fetchall()
        else:
            rows = _conn.execute(
                "SELECT id, name FROM users WHERE is_jailed=1").fetchall()
        return [dict(r) for r in rows]


def stats() -> dict:
    with _lock:
        c = _conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        t = _conn.execute("SELECT COALESCE(SUM(takido),0) FROM users").fetchone()[0]
        p = _conn.execute("SELECT COALESCE(SUM(points),0) FROM users").fetchone()[0]
        b = _conn.execute(
            "SELECT COUNT(*) FROM users WHERE blocked_until > ?",
            (int(time.time()),)).fetchone()[0]
        j = _conn.execute("SELECT COUNT(*) FROM users WHERE is_jailed=1").fetchone()[0]
        bt = _conn.execute("SELECT value FROM meta WHERE key='total_battles'").fetchone()
        return {
            "users": c, "takido": t, "points": p, "blocked": b, "jailed": j,
            "battles": int(bt[0]) if bt else 0,
        }


# ---------- کول‌داون‌ها ----------

def get_cooldown(uid: int, cmd: str) -> int:
    """ثانیه باقی‌مانده کول‌داون؛ ۰ یعنی آزاد."""
    with _lock:
        row = _conn.execute(
            "SELECT until FROM cooldowns WHERE user_id=? AND cmd=?", (uid, cmd)).fetchone()
        if not row:
            return 0
        remain = int(row[0] - time.time())
        if remain <= 0:
            _conn.execute("DELETE FROM cooldowns WHERE user_id=? AND cmd=?", (uid, cmd))
            _conn.commit()
            return 0
        return remain


def set_cooldown(uid: int, cmd: str, seconds: int):
    with _lock:
        until = int(time.time() + seconds)
        _conn.execute(
            "INSERT INTO cooldowns (user_id, cmd, until) VALUES (?,?,?) "
            "ON CONFLICT(user_id, cmd) DO UPDATE SET until=excluded.until",
            (uid, cmd, until))
        _conn.commit()


# ---------- وضعیت‌های مکالمه (نظردهی، فلوهای ادمین) ----------

def set_state(uid: int, kind: str, payload: str = ""):
    with _lock:
        _conn.execute(
            "INSERT INTO states (user_id, kind, payload) VALUES (?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET kind=excluded.kind, payload=excluded.payload",
            (uid, kind, payload))
        _conn.commit()


def get_state(uid: int):
    with _lock:
        row = _conn.execute("SELECT kind, payload FROM states WHERE user_id=?", (uid,)).fetchone()
        return (row["kind"], row["payload"]) if row else None


def del_state(uid: int):
    with _lock:
        _conn.execute("DELETE FROM states WHERE user_id=?", (uid,))
        _conn.commit()


# ---------- شمارنده‌ها ----------

def inc_meta(key: str, delta: int = 1):
    with _lock:
        _conn.execute(
            "INSERT INTO meta (key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=CAST(CAST(value AS INTEGER)+? AS TEXT)",
            (key, str(delta), delta))
        _conn.commit()
