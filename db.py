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
    """اتصال به دیتابیس و ساخت جداول (+ مایگریشن از نسخه‌های قبل)."""
    global _conn
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    _conn = sqlite3.connect(db_path, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    with _lock:
        # مایگریشن states: در نسخه ۱ کلید جدول user_id بود؛ از v1.1 کلید رشته‌ای است
        cols = [r[1] for r in _conn.execute("PRAGMA table_info(states)").fetchall()]
        if cols and "user_id" in cols:
            _conn.execute("DROP TABLE states")
        ucols = [r[1] for r in _conn.execute("PRAGMA table_info(users)").fetchall()]
        if ucols and "last_daily" not in ucols:
            _conn.execute("ALTER TABLE users ADD COLUMN last_daily INTEGER DEFAULT 0")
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
            created_at INTEGER DEFAULT 0,
            last_daily INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS cooldowns (
            user_id INTEGER,
            cmd TEXT,
            until INTEGER,
            PRIMARY KEY (user_id, cmd)
        );
        CREATE TABLE IF NOT EXISTS states (
            key TEXT PRIMARY KEY,
            kind TEXT,
            payload TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS items (
            user_id INTEGER,
            key TEXT,
            uses INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, key)
        );
        CREATE TABLE IF NOT EXISTS boxes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            key TEXT,
            open_at INTEGER,
            chat_id INTEGER DEFAULT 0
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
            "blocked_until=0, last_release_req='', last_daily=0 WHERE id=?", (uid,))
        _conn.execute("DELETE FROM cooldowns WHERE user_id=?", (uid,))
        _conn.execute("DELETE FROM items WHERE user_id=?", (uid,))
        _conn.execute("DELETE FROM boxes WHERE user_id=?", (uid,))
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


# ---------- وضعیت‌های مکالمه (نظردهی، گزارش، فلوهای ادمین) ----------
# کلید رشته‌ای: برای پیوی str(uid)، برای گروه "uid:chat_id"

def set_state(key: str, kind: str, payload: str = ""):
    with _lock:
        _conn.execute(
            "INSERT INTO states (key, kind, payload) VALUES (?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET kind=excluded.kind, payload=excluded.payload",
            (str(key), kind, payload))
        _conn.commit()


def get_state(key: str):
    with _lock:
        row = _conn.execute("SELECT kind, payload FROM states WHERE key=?",
                            (str(key),)).fetchone()
        return (row["kind"], row["payload"]) if row else None


def del_state(key: str):
    with _lock:
        _conn.execute("DELETE FROM states WHERE key=?", (str(key),))
        _conn.commit()


# ---------- فروشگاه: آیتم‌ها و جعبه‌ها ----------

def item_add(uid: int, key: str, uses: int):
    """uses به موجودی اضافه می‌کند (اگر آیتم نبود ساخته می‌شود)."""
    with _lock:
        _conn.execute(
            "INSERT INTO items (user_id, key, uses) VALUES (?,?,?) "
            "ON CONFLICT(user_id, key) DO UPDATE SET uses = uses + excluded.uses",
            (uid, key, uses))
        _conn.commit()


def item_get(uid: int, key: str):
    """تعداد باقی‌مانده استفاده از آیتم یا None (ندارد)."""
    with _lock:
        row = _conn.execute("SELECT uses FROM items WHERE user_id=? AND key=?",
                            (uid, key)).fetchone()
        return row[0] if row else None


def item_consume(uid: int, key: str):
    """یک استفاده کم می‌کند؛ اگر صفر شد آیتم حذف می‌شود."""
    with _lock:
        _conn.execute("UPDATE items SET uses = uses - 1 WHERE user_id=? AND key=?",
                      (uid, key))
        _conn.execute("DELETE FROM items WHERE user_id=? AND key=? AND uses <= 0",
                      (uid, key))
        _conn.commit()


def items_list(uid: int):
    with _lock:
        rows = _conn.execute("SELECT key, uses FROM items WHERE user_id=?",
                             (uid,)).fetchall()
        return [dict(r) for r in rows]


def box_add(uid: int, key: str, open_at: int, chat_id: int = 0) -> int:
    with _lock:
        cur = _conn.execute(
            "INSERT INTO boxes (user_id, key, open_at, chat_id) VALUES (?,?,?,?)",
            (uid, key, int(open_at), chat_id))
        _conn.commit()
        return cur.lastrowid


def boxes_due(now_ts: int):
    """جعبه‌هایی که زمان باز شدنشان رسیده."""
    with _lock:
        rows = _conn.execute("SELECT * FROM boxes WHERE open_at <= ?",
                             (int(now_ts),)).fetchall()
        return [dict(r) for r in rows]


def box_del(box_id: int):
    with _lock:
        _conn.execute("DELETE FROM boxes WHERE id=?", (box_id,))
        _conn.commit()


def boxes_list(uid: int):
    with _lock:
        rows = _conn.execute("SELECT id, key, open_at FROM boxes WHERE user_id=?",
                             (uid,)).fetchall()
        return [dict(r) for r in rows]


# ---------- برترین‌ها و جایزه روزانه ----------

def top_users(limit: int = 20):
    """کاربران برتر بر اساس امتیاز."""
    with _lock:
        rows = _conn.execute(
            "SELECT id, name, username, points, takido FROM users "
            "WHERE points > 0 ORDER BY points DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def group_members(chat_id: int):
    """کاربرانی که آخرین گروهشان همین گروه است."""
    with _lock:
        rows = _conn.execute(
            "SELECT id, name, username, points, takido FROM users WHERE last_group=?",
            (chat_id,)).fetchall()
        return [dict(r) for r in rows]


def can_claim_daily(uid: int) -> bool:
    u = get_user(uid)
    return bool(u) and time.time() - (u.get("last_daily") or 0) >= 86400


def set_daily_now(uid: int):
    with _lock:
        _conn.execute("UPDATE users SET last_daily=? WHERE id=?", (int(time.time()), uid))
        _conn.commit()


# ---------- شمارنده‌ها ----------

def inc_meta(key: str, delta: int = 1):
    with _lock:
        _conn.execute(
            "INSERT INTO meta (key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=CAST(CAST(value AS INTEGER)+? AS TEXT)",
            (key, str(delta), delta))
        _conn.commit()
