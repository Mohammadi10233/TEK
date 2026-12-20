# -*- coding: utf-8 -*-
"""تست‌های واحد هسته بات نیما تکیدو — بدون شبکه."""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PASS = 0
FAIL = []


def check(name, cond, extra=""):
    global PASS
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL.append(name)
        print(f"  ❌ {name} {extra}")


# ---------- levels ----------
print("[1] سیستم سطح")
import levels

EXPECTED = {2: 20, 3: 65, 4: 199, 5: 410, 6: 620, 7: 900, 8: 1700, 9: 2766,
            10: 3811, 11: 4999, 12: 6197, 13: 7346, 14: 8499, 15: 9641}
ok = all(levels.LEVELS[k] == v for k, v in EXPECTED.items())
check("آستانه‌های سطح ۲ تا ۱۵ مطابق جدول ادمین", ok,
      str({k: (levels.LEVELS[k], v) for k, v in EXPECTED.items() if levels.LEVELS[k] != v}))
check("سطح ۱۶ = ۱۵ + ۱۱۵۰", levels.LEVELS[16] == 10791)
check("سطح ۵۰", levels.LEVELS[50] == 9641 + 1150 * 35)
check("مونوتونیک بودن آستانه‌ها",
      all(levels.LEVELS[i] < levels.LEVELS[i + 1] for i in range(2, 50)))
check("level_for_points(0)=1", levels.level_for_points(0) == 1)
check("level_for_points(19)=1", levels.level_for_points(19) == 1)
check("level_for_points(20)=2", levels.level_for_points(20) == 2)
check("level_for_points(3811)=10", levels.level_for_points(3811) == 10)
check("level_for_points(9641)=15", levels.level_for_points(9641) == 15)
check("level_for_points(10^9)=50", levels.level_for_points(10**9) == 50)
nxt, need = levels.next_level_info(0)
check("next_level_info(0) = (2, 20)", (nxt, need) == (2, 20))
check("next_level_info(max) = (None, None)", levels.next_level_info(10**9) == (None, None))

# ---------- events ----------
print("[2] استخر اتفاقات نبرد")
import events
import re
import collections

total = events.total_count()
check(f"تعداد کل اتفاقات در بازه ۲۵۰-۵۰۰ (={total})", 250 <= total <= 500)
for st in ["STAGE1", "STAGE2", "STAGE3", "STAGE4", "WIN_LINES", "LOSE_LINES"]:
    check(f"{st} غیرخالی", len(getattr(events, st)) > 0)
all_ev = events.STAGE1 + events.STAGE2 + events.STAGE3 + events.STAGE4
dups = {k for k, v in collections.Counter(all_ev).items() if v > 1}
check("بدون تکرار دقیق", len(dups) == 0, str(list(dups)[:3]))
latin = [e for e in all_ev
         if re.findall(r"[A-Za-z]+", e.replace("{a}", "").replace("{b}", ""))]
check("بدون حروف لاتین ناخواسته", len(latin) == 0, str(latin[:2]))
check("render جایگزین درست", events.render("{a} {b}", "علی", "رضا") == "علی رضا")

# ---------- admin: پارس مدت و عدد ----------
print("[3] پارس مدت و عدد")
import admin

cases = [("2 دقیقه", 120), ("۳۰ دقیقه", 1800), ("3 روز", 259200),
         ("1 هفته", 604800), ("2 ماه", 5184000), ("دو ساعت", 7200),
         ("5 ساعت", 18000), ("10", 600)]
for txt, want in cases:
    got = admin.parse_duration(txt)
    check(f"parse_duration({txt!r})={want}", got == want, f"got {got}")
for bad in ["ساعت", "abc", "0", "-5 دقیقه", "2 سال", ""]:
    check(f"parse_duration({bad!r}) نامعتبر", admin.parse_duration(bad) is None)
check("parse_amount('۵۰')=50", admin.parse_amount("۵۰") == 50)
check("parse_amount('-5')=-5", admin.parse_amount("-5") == -5)
check("parse_amount('abc')=None", admin.parse_amount("abc") is None)

# ---------- tg: اعداد فارسی ----------
print("[4] ابزار فارسی")
from tg import fa, fmt_duration, btn
check("fa(12345)", fa(12345) == "۱۲٬۳۴۵")
check("fa('x')='x'", fa("x") == "x")
check("fmt_duration(3661)", fmt_duration(3661) == "۱ ساعت و ۱ دقیقه و ۱ ثانیه")
check("fmt_duration(65)", fmt_duration(65) == "۱ دقیقه و ۵ ثانیه")
b = btn("تست", callback="x", style="danger")
check("btn با style", b.get("style") == "danger" and b.get("callback_data") == "x")
b2 = btn("تست", url="https://t.me/x", style="purple_invalid")
check("btn: style نامعتبر حذف می‌شود", "style" not in b2 and b2.get("url"))

# ---------- db ----------
print("[5] لایه دیتابیس")
import db

tmp = tempfile.mkdtemp()
db.init(os.path.join(tmp, "test.db"))

db.ensure_user(111, "علی", "ali", -100123)
u = db.get_user(111)
check("ساخت کاربر", u and u["name"] == "علی" and u["last_group"] == -100123)
db.ensure_user(111, "علی دوم", "", 0)
check("به‌روزرسانی نام بدون تکرار رکورد", len(db.list_by("jailed")) == 0 and
      db.get_user(111)["name"] == "علی دوم")

bal = db.add_takido(111, 7)
check("add_takido", bal == 7)
bal = db.add_takido(111, -10)
check("تکیدو منفی تا صفر", bal == 0)
pts, lvl = db.add_points(111, 25)
check("add_points سطح ۲", pts == 25 and lvl == 2)

db.set_cooldown(111, "earn", 100)
r = db.get_cooldown(111, "earn")
check("کول‌داون فعال", 90 <= r <= 100)
db.set_cooldown(111, "earn", -5)
check("کول‌داون منفی = صفر", db.get_cooldown(111, "earn") == 0)

db.block_user(111, time.time() + 100)
check("is_blocked درست", db.is_blocked(111) is True)
db.block_user(111, time.time() - 10)
check("مسدودیت منقضی", db.is_blocked(111) is False)
db.block_user(111, time.time() + 100)
db.set_jail(111, True)
check("لیست مسدودها", any(r["id"] == 111 for r in db.list_by("blocked")))
check("لیست زندانی‌ها", any(r["id"] == 111 for r in db.list_by("jailed")))
db.release_all(111)
check("آزادسازی کامل", db.is_blocked(111) is False and db.get_user(111)["is_jailed"] == 0)

db.set_state(111, "feedback", "hello")
check("state", db.get_state(111) == ("feedback", "hello"))
db.del_state(111)
check("del state", db.get_state(111) is None)

db.set_last_release_date(111, "2026-12-20")
check("تاریخ درخواست آزادسازی", db.get_user(111)["last_release_req"] == "2026-12-20")

db.reset_user(111)
u = db.get_user(111)
check("ریست کامل", u["takido"] == 0 and u["points"] == 0 and u["is_jailed"] == 0)

s = db.stats()
check("آمار", s["users"] == 1 and s["takido"] == 0)
db.inc_meta("total_battles", 3)
db.inc_meta("total_battles")
check("شمارنده نبردها", db.stats()["battles"] == 4)

# ---------- خلاصه ----------
print("\n" + "=" * 50)
print(f"نتیجه: {PASS} موفق | {len(FAIL)} ناموفق")
if FAIL:
    print("شکست‌ها:", FAIL)
    sys.exit(1)
print("🎉 همه تست‌های واحد سبز شدند!")
