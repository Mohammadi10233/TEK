# -*- coding: utf-8 -*-
"""فروشگاه تکیدویی — آیتم‌های نبرد و جعبه‌ها با دکمه‌های ۲× شبکه.

قفل‌شدگی بر اساس سطح: دکمه قرمز فقط 🔒 | باز: دکمه سبز با نام آیتم.
جعبه‌ها بعد از خرید در زمان مقرر باز می‌شوند و نتیجه در پیوی اعلان می‌شود.
"""
import random
import time

import config
import db
from levels import level_for_points
from tg import btn, fa, fa_date, fmt_duration, TGError

# ---- آیتم‌های نبرد (uses=0 یعنی دائمی) ----
BATTLE_ITEMS = [
    {"key": "tshirt", "emoji": "🤭", "name": "تیشرت نیما", "uses": 1, "boost": 17,
     "price": 25, "level": 2},
    {"key": "fire", "emoji": "😁", "name": "آتش نیواد", "uses": 1, "boost": 25,
     "price": 60, "level": 2},
    {"key": "poison", "emoji": "🗿", "name": "گل سمی", "uses": 2, "boost": 35,
     "price": 188, "level": 4},
    {"key": "staff", "emoji": "😐", "name": "عصای شیطان", "uses": 3, "boost": 50,
     "price": 550, "level": 6},
    {"key": "storm", "emoji": "🌊", "name": "طوفان جهنم", "uses": 10, "boost": 65,
     "price": 2614, "level": 8},
    {"key": "electric", "emoji": "⚡", "name": "انرژی الکتریسیته", "uses": 20, "boost": 70,
     "price": 4921, "level": 10},
    {"key": "sandyair", "emoji": "🌪️", "name": "هوای شنی", "uses": 0, "boost": 19,
     "price": 10000, "level": 12},
]

# ---- جعبه‌ها ----
BOXES = [
    {"key": "iron", "emoji": "📦", "name": "جعبه آهنی", "tmin": 1, "tmax": 10,
     "pmin": 0, "pmax": 0, "open_min": 20, "price": 6, "level": 2},
    {"key": "copper", "emoji": "🧱", "name": "جعبه مسی", "tmin": 3, "tmax": 25,
     "pmin": 0, "pmax": 0, "open_min": 30, "price": 15, "level": 3},
    {"key": "gold", "emoji": "🥇", "name": "جعبه طلایی", "tmin": 10, "tmax": 50,
     "pmin": 0, "pmax": 0, "open_min": 40, "price": 25, "level": 5},
    {"key": "diamond", "emoji": "💎", "name": "جعبه الماسی", "tmin": 25, "tmax": 100,
     "pmin": 0, "pmax": 0, "open_min": 50, "price": 59, "level": 7},
    {"key": "magic", "emoji": "🔮", "name": "جعبه جادویی", "tmin": 50, "tmax": 200,
     "pmin": 0, "pmax": 0, "open_min": 60, "price": 115, "level": 9},
    {"key": "tekbox", "emoji": "🗽", "name": "جعبه تکیدویی", "tmin": 150, "tmax": 400,
     "pmin": 10, "pmax": 30, "open_min": 70, "price": 225, "level": 11},
]

ITEM_BY_KEY = {it["key"]: it for it in BATTLE_ITEMS}
BOX_BY_KEY = {b["key"]: b for b in BOXES}


def find_battle_item(key: str):
    return ITEM_BY_KEY.get(key)


def find_box(key: str):
    return BOX_BY_KEY.get(key)


def item_db_key(it: dict) -> str:
    return f"i:{it['key']}"


def uses_text(it: dict) -> str:
    if it["uses"] == 0:
        return "دائمی"
    names = {1: "یکبار مصرف", 2: "دوبار مصرف", 3: "سه‌بار مصرف",
             10: "ده‌بار مصرف", 20: "بیست‌بار مصرف"}
    return names.get(it["uses"], f"{it['uses']} بار مصرف")


def shop_text(uid: int) -> str:
    u = db.get_user(uid)
    bal = u["takido"] if u else 0
    lines = [
        "🛍 فروشگاه تکیدویی 🗽",
        "━━━━━━━━━━━━━",
        f"💰 تکیدو تو: {fa(bal)}",
        "",
        "⚔️ آیتم‌های نبرد (قدرت بیشتر در نبرد):",
    ]
    for it in BATTLE_ITEMS:
        lock = "🔒" if level_for_points(u["points"] if u else 0) < it["level"] else "✅"
        lines.append(f"• {it['emoji']} {it['name']} | {uses_text(it)} | "
                     f"+{it['boost']}% قدرت | {fa(it['price'])} تکیدو | سطح {fa(it['level'])} {lock}")
    lines.append("")
    lines.append("📦 جعبه‌ها (بعد از خرید در زمان مقرر باز می‌شوند و نتیجه در پیوی می‌آید):")
    for b in BOXES:
        lock = "🔒" if level_for_points(u["points"] if u else 0) < b["level"] else "✅"
        reward = f"{fa(b['tmin'])}-{fa(b['tmax'])} تکیدو"
        if b["pmax"]:
            reward += f" + {fa(b['pmin'])}-{fa(b['pmax'])} امتیاز"
        lines.append(f"• {b['emoji']} {b['name']} | {reward} | باز شدن: {b['open_min']} دقیقه | "
                     f"{fa(b['price'])} تکیدو | سطح {fa(b['level'])} {lock}")
    lines.append("")
    lines.append("👇 روی دکمه بزن تا بخری! آیتم‌های قفل‌شده تا رسیدن به سطحشان غیرفعال‌اند.")
    return "\n".join(lines)


def shop_keyboard(uid: int):
    u = db.get_user(uid)
    level = level_for_points(u["points"] if u else 0)
    kb, row = [], []
    for it in BATTLE_ITEMS:
        if level >= it["level"]:
            row.append(btn(f"{it['emoji']} {it['name']}", f"buy:i:{it['key']}", style="success"))
        else:
            row.append(btn("🔒", f"buy:i:{it['key']}", style="danger"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    row = []
    for b in BOXES:
        if level >= b["level"]:
            row.append(btn(f"{b['emoji']} {b['name']}", f"buy:b:{b['key']}", style="success"))
        else:
            row.append(btn("🔒", f"buy:b:{b['key']}", style="danger"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([btn("🎒 کیف من", "bag", style="primary"),
               btn("❌ بستن", "shop:close", style="danger")])
    return kb


# ---------- خرید ----------

def handle_buy(api, cb: dict, spec_key: str):
    """spec_key مثل i:tshirt یا b:iron"""
    kind, key = spec_key.split(":", 1)
    uid = cb["from"]["id"]
    cid = cb["id"]
    chat_id = (cb.get("message") or {}).get("chat", {}).get("id", uid)
    u = db.get_user(uid)
    if u is None:
        api.answer_callback(cid, "اول در گروه با من کار کن!", alert=True)
        return
    level = level_for_points(u["points"])

    if kind == "i":
        it = ITEM_BY_KEY.get(key)
    else:
        it = BOX_BY_KEY.get(key)
    if not it:
        api.answer_callback(cid, "آیتم پیدا نشد!", alert=True)
        return

    if level < it["level"]:
        api.answer_callback(cid, f"🔒 در سطح {it['level']} باز می‌شود! فعلاً سطحت {level} است.",
                            alert=True)
        return
    if u["takido"] < it["price"]:
        need = it["price"] - u["takido"]
        api.answer_callback(cid, f"💰 تکیدو کافی نداری! {need} تکیدو دیگر لازم داری.", alert=True)
        return
    if kind == "i" and it["uses"] == 0 and db.item_get(uid, f"i:{key}") is not None:
        api.answer_callback(cid, "این آیتم دائمی است و فقط یک‌بار قابل خرید است!", alert=True)
        return

    db.add_takido(uid, -it["price"])
    if kind == "i":
        db.item_add(uid, f"i:{key}", it["uses"] if it["uses"] > 0 else 1)
        msg = (f"✅ خرید موفق!\n\n{it['emoji']} {it['name']} ({uses_text(it)})\n"
               f"⚔️ قدرت نبرد: +{it['boost']}%\n"
               f"💰 پرداخت: {fa(it['price'])} تکیدو | موجودی: {fa(db.get_user(uid)['takido'])}\n\n"
               f"در نبرد بعدی‌ات خودکار استفاده می‌شود! 🥋")
    else:
        open_at = time.time() + it["open_min"] * 60
        db.box_add(uid, key, open_at, chat_id)
        msg = (f"✅ خرید موفق!\n\n{it['emoji']} {it['name']}\n"
               f"🎁 جایزه: {fa(it['tmin'])}-{fa(it['tmax'])} تکیدو"
               + (f" + {fa(it['pmin'])}-{fa(it['pmax'])} امتیاز" if it["pmax"] else "") + "\n"
               f"⏳ باز شدن: {it['open_min']} دقیقه دیگر ({fa_date(open_at)})\n"
               f"💰 پرداخت: {fa(it['price'])} تکیدو | موجودی: {fa(db.get_user(uid)['takido'])}\n\n"
               f"نتیجه در پیوی برایت ارسال می‌شود! 📬")
    api.answer_callback(cid, "خرید شد! 🛍")
    api.send_message(chat_id, msg)


def bag_text(uid: int) -> str:
    u = db.get_user(uid)
    lines = ["🎒 کیف تکیدویی تو", "━━━━━━━━━━━━━"]
    inv = db.items_list(uid)
    if inv:
        lines.append("⚔️ آیتم‌های نبرد:")
        for row in inv:
            it = ITEM_BY_KEY.get(row["key"].split(":", 1)[1])
            if it:
                lines.append(f"• {it['emoji']} {it['name']} | "
                             + ("دائمی ✨" if it["uses"] == 0 else f"{fa(row['uses'])} بار مانده")
                             + f" | +{it['boost']}%")
    else:
        lines.append("⚔️ آیتم نبردی نداری! از فروشگاه بخر.")
    lines.append("")
    boxes = db.boxes_list(uid)
    if boxes:
        lines.append("📦 جعبه‌های در راه:")
        for b in boxes:
            box = BOX_BY_KEY.get(b["key"])
            remain = max(0, int(b["open_at"] - time.time()))
            lines.append(f"• {box['emoji']} {box['name']} | باز شدن: {fmt_duration(remain)} دیگر")
    else:
        lines.append("📦 جعبه‌ای در راه نیست!")
    lines.append("")
    lines.append(f"💰 تکیدو: {fa(u['takido'] if u else 0)} | "
                 f"⭐ امتیاز: {fa(u['points'] if u else 0)}")
    return "\n".join(lines)


# ---------- قدرت نبرد ----------

def use_battle_item(uid: int):
    """قوی‌ترین آیتم مصرفی را مصرف می‌کند + دائمی‌ها همیشه فعال‌اند.
    خروجی: (درصد قدرت اضافه، نام آیتم یا None)"""
    perm_boost, perm_name = 0, None
    best = None
    for it in BATTLE_ITEMS:
        uses = db.item_get(uid, item_db_key(it))
        if uses is None:
            continue
        if it["uses"] == 0:  # دائمی
            perm_boost += it["boost"]
            perm_name = it["name"]
        elif best is None or it["boost"] > best[1]["boost"]:
            best = (uses, it)
    boost, name = perm_boost, perm_name
    if best:
        _uses, it = best
        db.item_consume(uid, item_db_key(it))
        boost += it["boost"]
        name = f"{name} + {it['name']}" if name else it["name"]
    return boost, name


# ---------- باز شدن جعبه‌ها ----------

def open_due_boxes(api) -> int:
    """جعبه‌های آماده را باز می‌کند و نتیجه را در پیوی اعلان می‌کند."""
    from admin import notify_user
    opened = 0
    now = time.time()
    for b in db.boxes_due(now):
        box = BOX_BY_KEY.get(b["key"])
        if not box:
            db.box_del(b["id"])
            continue
        t = random.randint(box["tmin"], box["tmax"])
        p = random.randint(box["pmin"], box["pmax"]) if box["pmax"] else 0
        db.add_takido(b["user_id"], t)
        if p:
            db.add_points(b["user_id"], p)
        db.box_del(b["id"])
        opened += 1
        text = (f"📦 {box['name']} تو باز شد!\n\n"
                f"🎁 جایزه: {fa(t)} تکیدو 💰"
                + (f" و {fa(p)} امتیاز ⭐" if p else "") + "\n"
                f"💰 موجودی جدید: {fa(db.get_user(b['user_id'])['takido'])}\n\n"
                f"🗽 نیما تکیدو")
        try:
            notify_user(api, b["user_id"], text)
        except TGError:
            pass
    return opened
