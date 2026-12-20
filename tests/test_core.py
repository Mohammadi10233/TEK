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

# ---------- tg: اعداد انگلیسی ----------
print("[4] ابزار اعداد انگلیسی")
from tg import fa, fmt_duration, btn
check("fa(12345) انگلیسی بدون جداکننده", fa(12345) == "12345")
check("fa(1001) آیدی بدون ٬", fa(1001) == "1001")
check("fa('x')='x'", fa("x") == "x")
check("fmt_duration(3661)", fmt_duration(3661) == "1 ساعت و 1 دقیقه و 1 ثانیه")
check("fmt_duration(65)", fmt_duration(65) == "1 دقیقه و 5 ثانیه")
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

# ---------- چیستان‌ها ----------
print("[6] استخر چیستان‌ها")
import riddles
import games

total_r = len(riddles.RIDDLES)
c = riddles.counts()
check(f"دقیقاً 300 چیستان (={total_r})", total_r == 300)
check("30 آسان", c.get(1, 0) == 30, str(c))
check("200 متوسط", c.get(2, 0) == 200, str(c))
check("70 سخت", c.get(3, 0) == 70, str(c))
qs = [q for q, _, _ in riddles.RIDDLES]
check("بدون سوال تکراری", len(set(qs)) == len(qs))
r = riddles.pick_random()
check("pick_random ساختار درست", len(r) == 3 and r[2] in (1, 2, 3))
# ماسک: خط تیره دقیقا به اندازه حروف پنهان
for ans in ["نیتروژن", "آب", "خلیج فارس", "H2O", "دی‌ان‌ای"]:
    m = games._mask(ans)
    letters = [i for i, ch in enumerate(ans) if ch.isalpha()]
    dashes = sum(1 for ch in m if ch == "-")
    shown = sum(1 for i, ch in enumerate(m) if ch.isalpha())
    check(f"ماسک «{ans}»: خط‌ها={dashes} نمایش={shown} کل={len(letters)}",
          dashes + shown == len(letters) and shown >= 1 and letters[0] in [i for i, ch in enumerate(m) if ch.isalpha() and m[i] == ans[i]])
# جواب صحیح/غلط
check("norm: فاصله‌ها نادیده", games._norm_answer("نیتر وژن") == "نیتروژن")
check("norm: نیم‌فاصله و علامت", games._norm_answer("نــیتروژــن؟!") == "نیتروژن")
check("norm: ک/ی عربی", games._norm_answer("كتاب") == "کتاب")
check("جواب غلط پذیرفته نمی‌شود", games._norm_answer("اکسیژن") != games._norm_answer("نیتروژن"))

# ---------- فروشگاه: کاتالوگ ----------
print("[7] کاتالوگ فروشگاه")
import shop
check("7 آیتم نبرد", len(shop.BATTLE_ITEMS) == 7)
check("6 جعبه", len(shop.BOXES) == 6)
exp_items = {"tshirt": (1, 17, 25, 2), "fire": (1, 25, 60, 2), "poison": (2, 35, 188, 4),
             "staff": (3, 50, 550, 6), "storm": (10, 65, 2614, 8),
             "electric": (20, 70, 4921, 10), "sandyair": (0, 19, 10000, 12)}
for k, (uses, boost, price, level) in exp_items.items():
    it = shop.ITEM_BY_KEY.get(k)
    check(f"آیتم {k} طبق مشخصات", it and (it["uses"], it["boost"], it["price"], it["level"])
          == (uses, boost, price, level),
          str(it) if it else "پیدا نشد")
exp_boxes = {"iron": (1, 10, 20, 6, 2), "copper": (3, 25, 30, 15, 3), "gold": (10, 50, 40, 25, 5),
             "diamond": (25, 100, 50, 59, 7), "magic": (50, 200, 60, 115, 9),
             "tekbox": (150, 400, 70, 225, 11)}
for k, (tmin, tmax, omin, price, level) in exp_boxes.items():
    b = shop.BOX_BY_KEY.get(k)
    check(f"جعبه {k} طبق مشخصات", b and (b["tmin"], b["tmax"], b["open_min"], b["price"], b["level"])
          == (tmin, tmax, omin, price, level),
          str(b) if b else "پیدا نشد")
# کیبورد: قفل قرمز فقط 🔒 / باز سبز با نام
db2_uid = 555
db.ensure_user(db2_uid, "کیف", "", -100)
db.add_points(db2_uid, 5)  # سطح 1 → همه قفل
kb = shop.shop_keyboard(db2_uid)
flat = [b for row in kb for b in row]
check("کیبورد فروشگاه شبکه 2 ستونی", all(len(row) <= 2 for row in kb))
locked = [b for b in flat if b["callback_data"].startswith("buy:") and b["text"] == "🔒"]
check("آیتم‌های سطح 1 همگی قفل قرمز فقط 🔒", len(locked) == 13 and
      all(b["style"] == "danger" for b in locked), f"locked={len(locked)}")
db.add_points(db2_uid, 60)  # سطح 3 → آیتم‌های سطح 2 و 3 باز
kb = shop.shop_keyboard(db2_uid)
flat = [b for row in kb for b in row]
unlocked = [b for b in flat if b["callback_data"].startswith("buy:") and b["text"] != "🔒"]
check("در سطح 3: 2 آیتم نبرد + 2 جعبه باز است", len(unlocked) == 4 and
      all(b["style"] == "success" for b in unlocked), f"unlocked={[b['text'] for b in unlocked]}")

# ---------- db جدید: آیتم، جعبه، برترین‌ها، روزانه ----------
print("[8] امکانات جدید دیتابیس")
db.item_add(111, "i:tshirt", 1)
check("افزودن آیتم", db.item_get(111, "i:tshirt") == 1)
db.item_add(111, "i:tshirt", 2)
check("پشته‌ای شدن آیتم", db.item_get(111, "i:tshirt") == 3)
db.item_consume(111, "i:tshirt")
check("مصرف آیتم", db.item_get(111, "i:tshirt") == 2)
db.item_consume(111, "i:tshirt")
db.item_consume(111, "i:tshirt")
check("حذف آیتم تمام‌شده", db.item_get(111, "i:tshirt") is None)
check("دائمی مثل هوای شنی: uses=0 در کاتالوگ", shop.ITEM_BY_KEY["sandyair"]["uses"] == 0)

bid = db.box_add(111, "iron", int(time.time() - 10), -100)
check("جعبه سررسیده", any(b["id"] == bid for b in db.boxes_due(int(time.time()))))
bid2 = db.box_add(111, "gold", int(time.time() + 1000), -100)
check("جعبه هنوز بسته", not any(b["id"] == bid2 for b in db.boxes_due(int(time.time()))))
db.box_del(bid)
db.box_del(bid2)
check("حذف جعبه", not any(b["id"] == bid for b in db.boxes_due(int(time.time()))))

db.ensure_user(222, "رضا", "", -100)
db.add_points(222, 100)
top = db.top_users(10)
check("برترین‌ها مرتب", top and top[0]["points"] >= top[-1]["points"] and
      any(x["id"] == 222 for x in top))
members = db.group_members(-100123)
check("اعضای گروه", any(x["id"] == 111 for x in members))

check("جایزه روزانه آزاد است", db.can_claim_daily(222) is True)
db.set_daily_now(222)
check("جایزه روزانه قفل شد", db.can_claim_daily(222) is False)

# قدرت نبرد: مصرف بهترین آیتم
db.ensure_user(333, "مبارز", "", -100)
db.add_points(333, 300)  # سطح 4
db.item_add(333, "i:tshirt", 1)   # 17%
db.item_add(333, "i:fire", 1)     # 25% → بهترین
db.item_add(333, "i:sandyair", 1) # دائمی 19%
boost, name = shop.use_battle_item(333)
check("قدرت = دائمی + بهترین مصرفی", boost == 44 and "آتش نیواد" in str(name), f"{boost}|{name}")
check("بهترین آیتم مصرف شد", db.item_get(333, "i:fire") is None)
check("تیشرت دست‌نخورده", db.item_get(333, "i:tshirt") == 1)
boost2, _ = shop.use_battle_item(333)
check("نبرد بعدی: دائمی + تیشرت", boost2 == 36, str(boost2))

# ---------- خلاصه ----------
print("\n" + "=" * 50)
print(f"نتیجه: {PASS} موفق | {len(FAIL)} ناموفق")
if FAIL:
    print("شکست‌ها:", FAIL)
    sys.exit(1)
print("🎉 همه تست‌های واحد سبز شدند!")
