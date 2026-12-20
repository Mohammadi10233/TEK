# -*- coding: utf-8 -*-
"""مسیریابی آپدیت‌های بات نیما تکیدو — گروه‌ها و پیوی."""
import json
import random
import re

import admin
import battle
import config
import db
import games
import shop
from levels import LEVELS, level_for_points, MAX_LEVEL, next_level_info
from tg import btn, fa, fa_date, fmt_duration, now_tz, TGError

BLOCKED_TEXT = "شما مسدود شده اید، لطفاً تا اتمام مسدودیت صبر کنید..."

HELP_WORDS = {"کمک", "دستورات", "راهنما"}
EARN_TEXT = "نیما تکیدو"
BATTLE_TEXT = "نبرد تکیدویی"
PROFILE_ME_TEXT = "پروفایل تکیدویم"
PROFILE_REPLY_TEXT = "پروفایل تکیدویی"
REPORT_TEXT = "گزارش"
RIDDLE_TEXT = "چیستان"
DATE_WORDS = {"تاریخ", "ساعت", "زمان"}
KISS_TEXT = "نیما ماچ کن"
TOP_TEXT = "برترین ها"
DAILY_TEXT = "جایزه روزانه"
SHOP_TEXT = "فروشگاه تکیدویی"

EARN_VARIANTS = [
    "🥋 {name} با انرژی به نیما تکیدو سلام داد و {t} تکیدو و {p} امتیاز گرفت! 💪",
    "🗽 {name} روح نیما تکیدو را زنده کرد؛ {t} تکیدو و {p} امتیاز برایش!",
    "🥇 {name} با ذکر «نیما تکیدو» {t} تکیدو و {p} امتیاز شکار کرد!",
    "🔥 {name} انگار کمربند مشکی دارد! {t} تکیدو و {p} امتیاز گرفت!",
]


def _is_help(t: str) -> bool:
    return t in HELP_WORDS or t.startswith("/help")


def _is_command(t: str) -> bool:
    return (t == EARN_TEXT or _is_help(t) or t == BATTLE_TEXT
            or t == PROFILE_ME_TEXT or t == PROFILE_REPLY_TEXT
            or t == REPORT_TEXT or t == RIDDLE_TEXT or t in DATE_WORDS
            or t == KISS_TEXT or t == TOP_TEXT or t == DAILY_TEXT
            or t == SHOP_TEXT)


def normalize(text: str) -> str:
    t = (text or "").strip().lower()
    t = t.replace("ي", "ی").replace("ك", "ک").replace("‌", " ")
    t = re.sub(r"\s+", " ", t)
    return t


def display_name(u: dict) -> str:
    return (u.get("first_name") or u.get("full_name")
            or ("@" + u["username"] if u.get("username") else "کاربر"))


def username_or_dash(u: dict) -> str:
    return "@" + u["username"] if u.get("username") else "-"


def blocked_reply(api, chat_id: int, reply_to=None):
    api.send_message(chat_id, BLOCKED_TEXT,
                     keyboard=[[btn("🔓 آزادم کنید", "rel", style="success")]],
                     reply_to=reply_to)


# ---------- آپدیت اصلی ----------

def handle_update(api, upd: dict):
    try:
        if upd.get("my_chat_member"):
            handle_my_chat_member(api, upd["my_chat_member"])
        elif upd.get("callback_query"):
            handle_callback(api, upd["callback_query"])
        elif upd.get("message"):
            handle_message(api, upd["message"])
    except TGError as e:
        print(f"[TGError] {e}")
    except Exception:
        import traceback
        traceback.print_exc()


def handle_my_chat_member(api, mcm: dict):
    chat = mcm["chat"]
    old = mcm["old_chat_member"]["status"]
    new = mcm["new_chat_member"]["status"]
    if chat["type"] in ("group", "supergroup") and old in ("left", "kicked") and \
            new in ("member", "administrator"):
        api.send_message(chat["id"],
                         "🥋 سلام بچه‌ها! من نیما تکیدو هستم! 🗽\n"
                         "من مخصوص گروه‌ها هستم و این امکانات را دارم:\n\n"
                         "• 💰 کسب تکیدو و امتیاز → بنویسید «نیما تکیدو»\n"
                         "• ⚔️ نبرد تکیدویی → روی یکدیگر ریپلای کنید\n"
                         "• 🥋 پروفایل تکیدویم → پروفایل با عکس و سطح\n"
                         "• 🎖 سطح‌بندی تا سطح 50\n\n"
                         "✅ من Privacy Mode را خودم خاموش کرده‌ام؛ بدون ادمین بودن هم "
                         "همه دستورات را می‌بینم و جواب می‌دهم!\n"
                         "برای دیدن همه دستورات بنویسید: کمک")


# ---------- پیام‌ها ----------

def handle_message(api, msg: dict):
    frm = msg.get("from")
    if not frm or frm["id"] == api.bot_id:
        return
    chat_type = msg.get("chat", {}).get("type", "")
    if chat_type == "private":
        handle_private(api, msg, frm)
    elif chat_type in ("group", "supergroup"):
        handle_group(api, msg, frm)


def handle_group(api, msg: dict, frm: dict):
    text = msg.get("text") or ""
    if not text:
        return
    uid = frm["id"]
    chat_id = msg["chat"]["id"]
    db.ensure_user(uid, display_name(frm), frm.get("username", ""), chat_id)

    t = normalize(text)
    state_key = f"{uid}:{chat_id}"

    # ---- چیستان: پاسخ با ریپلای روی پیام چیستان (اولویت اول) ----
    if games.riddle_answer(msg, api):
        return

    # ---- ادامه فلو گزارش (ریپلای → متن گزارش) ----
    state = db.get_state(state_key)
    if state and state[0] == "report":
        if t == "لغو":
            db.del_state(state_key)
            api.send_message(chat_id, "❌ گزارش لغو شد.", reply_to=msg["message_id"])
            return
        if not _is_command(t):
            capture_report(api, msg, frm, state[1], state_key)
            return

    if not _is_command(t):
        return  # پیام‌های عادی گروه نادیده گرفته می‌شوند

    # ---- چک مسدودیت (هر دستور) ----
    if db.is_blocked(uid):
        blocked_reply(api, chat_id, msg["message_id"])
        return

    if t == EARN_TEXT:
        cmd_earn(api, msg, frm)
    elif _is_help(t):
        cmd_help(api, msg)
    elif t == BATTLE_TEXT:
        if db.get_user(uid)["is_jailed"]:
            api.send_message(chat_id,
                             "⛓ تو زندانی هستی! تا آزاد شدن، نبرد تکیدویی برایت غیرفعال است.",
                             reply_to=msg["message_id"])
            return
        battle.cmd_battle(msg, api, api.bot_id)
    elif t == PROFILE_ME_TEXT:
        send_profile(api, chat_id, uid, msg["message_id"])
    elif t == PROFILE_REPLY_TEXT:
        reply = msg.get("reply_to_message")
        target = (reply or {}).get("from")
        if not target or target["id"] in (uid, api.bot_id):
            api.send_message(chat_id,
                             "⚠️ برای دیدن پروفایل یک کاربر، روی پیامش ریپلای کن و بنویس «پروفایل تکیدویی»!",
                             reply_to=msg["message_id"])
            return
        db.ensure_user(target["id"], display_name(target), target.get("username", ""), chat_id)
        send_profile(api, chat_id, target["id"], msg["message_id"])
    elif t == REPORT_TEXT:
        cmd_report(api, msg, frm)
    elif t == RIDDLE_TEXT:
        games.cmd_riddle(msg, api, api.bot_id)
    elif t in DATE_WORDS:
        api.send_message(chat_id, games.date_text(), reply_to=msg["message_id"])
    elif t == KISS_TEXT:
        games.cmd_kiss(msg, api, api.bot_id)
    elif t == TOP_TEXT:
        api.send_message(chat_id, games.top_text(), parse_mode="HTML",
                         reply_to=msg["message_id"])
    elif t == DAILY_TEXT:
        games.cmd_daily(msg, api)
    elif t == SHOP_TEXT:
        cmd_shop(api, msg, frm)


def cmd_report(api, msg: dict, frm: dict):
    """دستور «گزارش» با ریپلای → گرفتن متن گزارش → ارسال برای ادمین کل."""
    chat_id = msg["chat"]["id"]
    uid = frm["id"]
    state_key = f"{uid}:{chat_id}"
    reply = msg.get("reply_to_message")
    target = (reply or {}).get("from") if reply else None
    if not target or target["id"] == api.bot_id:
        api.send_message(chat_id,
                         "🕵️ برای گزارش، روی پیام کاربر مورد نظر ریپلای کن و بنویس «گزارش»!",
                         reply_to=msg["message_id"])
        return
    payload = json.dumps({
        "target_id": target["id"],
        "target_name": display_name(target),
        "target_username": target.get("username", ""),
        "target_text": (reply.get("text") or "(بدون متن)")[:200],
        "chat_id": chat_id,
    }, ensure_ascii=False)
    db.set_state(state_key, "report", payload)
    api.send_message(chat_id,
                     "🕵️ گزارشت ثبت شد! حالا دلیل گزارش را بنویس (تا 750 کاراکتر).\n"
                     "برای لغو بنویس: لغو",
                     reply_to=msg["message_id"])


def capture_report(api, msg: dict, frm: dict, payload: str, state_key: str):
    """متن گزارش کاربر در گروه را می‌گیرد و برای ادمین کل می‌فرستد."""
    chat_id = msg["chat"]["id"]
    uid = frm["id"]
    report_text = (msg.get("text") or "").strip()
    if len(report_text) > config.REPORT_MAX_CHARS:
        api.send_message(chat_id,
                         f"❗️ متن گزارش بیش از {config.REPORT_MAX_CHARS} کاراکتر است؛ کوتاه‌ترش کن!",
                         reply_to=msg["message_id"])
        return
    db.del_state(state_key)
    data = json.loads(payload)
    admin_msg = (f"🚨 گزارش جدید\n━━━━━━━━━━━━━\n"
                 f"👤 گزارش‌دهنده: {display_name(frm)} | {username_or_dash(frm)}\n"
                 f"🆔 آیدی گزارش‌دهنده: {fa(uid)}\n"
                 f"👥 شناسه گروه: {fa(chat_id)}\n"
                 f"━━━━━━━━━━━━━\n"
                 f"⚠️ گزارش‌شده: {data['target_name']} | "
                 f"{'@' + data['target_username'] if data['target_username'] else '-'}\n"
                 f"🆔 آیدی گزارش‌شده: {fa(data['target_id'])}\n"
                 f"💬 پیام گزارش‌شده: {data['target_text']}\n"
                 f"━━━━━━━━━━━━━\n"
                 f"📝 متن گزارش:\n{report_text}\n"
                 f"━━━━━━━━━━━━━\n"
                 f"📅 تاریخ: {fa_date()}")
    try:
        api.send_message(config.ADMIN_ID, admin_msg)
        api.send_message(chat_id, "✅ گزارش برای ادمین کل ارسال شد! ممنون از مراقبتت 🗽",
                         reply_to=msg["message_id"])
    except TGError:
        api.send_message(chat_id, "⚠️ ارسال گزارش ناموفق بود! بعداً دوباره امتحان کن.",
                         reply_to=msg["message_id"])


def cmd_shop(api, msg: dict, frm: dict):
    uid = frm["id"]
    chat_id = msg["chat"]["id"]
    u = db.get_user(uid)
    level = level_for_points(u["points"] if u else 0)
    if level < config.SHOP_MIN_LEVEL:
        api.send_message(chat_id,
                         f"🛍 فروشگاه تکیدویی در سطح {config.SHOP_MIN_LEVEL} باز می‌شود!\n"
                         f"فعلاً سطحت {level} است؛ بجنگ و امتیاز جمع کن! ⚔️",
                         reply_to=msg["message_id"])
        return
    api.send_message(chat_id, shop.shop_text(uid), keyboard=shop.shop_keyboard(uid),
                     reply_to=msg["message_id"])


def cmd_earn(api, msg: dict, frm: dict):
    uid = frm["id"]
    chat_id = msg["chat"]["id"]
    if db.get_user(uid)["is_jailed"]:
        api.send_message(chat_id,
                         "⛓ تو زندانی هستی! تا آزاد شدن، دستور «نیما تکیدو» برایت غیرفعال است.",
                         reply_to=msg["message_id"])
        return
    remain = db.get_cooldown(uid, "earn")
    if remain:
        api.send_message(chat_id,
                         f"⏳ {display_name(frm)} کول‌داون فعاله! بعد از {fmt_duration(remain)} دوباره امتحان کن.",
                         reply_to=msg["message_id"])
        return

    t = random.randint(config.EARN_TAKIDO_MIN, config.EARN_TAKIDO_MAX)
    p = random.randint(config.EARN_POINTS_MIN, config.EARN_POINTS_MAX)
    before_level = level_for_points(db.get_user(uid)["points"])
    db.add_takido(uid, t)
    pts, after_level = db.add_points(uid, p)
    db.set_cooldown(uid, "earn", config.EARN_COOLDOWN)

    text = random.choice(EARN_VARIANTS).format(name=display_name(frm), t=fa(t), p=fa(p))
    text += f"\n💰 تکیدو: {fa(db.get_user(uid)['takido'])} | ⭐ امتیاز: {fa(pts)} | 🎚 سطح: {fa(after_level)}"
    if after_level > before_level:
        text += f"\n\n🎖 ترفیع سطح! {display_name(frm)} به سطح {fa(after_level)} رسید!"
    api.send_message(chat_id, text, reply_to=msg["message_id"])


def cmd_help(api, msg: dict):
    help_text = (
        "🥋 راهنمای نیما تکیدو 🗽\n"
        "━━━━━━━━━━━━━\n"
        "• `نیما تکیدو` → کسب 3 تا 7 تکیدو و 1 تا 3 امتیاز (کول‌داون: 5 دقیقه)\n\n"
        "• `نبرد تکیدویی` → روی یک کاربر ریپلای کن؛ نبرد 1 دقیقه‌ای با اتفاقات زنده هر 15 ثانیه\n"
        "   🏆 برنده: 4 تا 9 تکیدو + 2 تا 4 امتیاز | باخت: هیچی (کول‌داون: 10 دقیقه)\n\n"
        "• `پروفایل تکیدویم` → پروفایل خودت با عکس و نوار پیشرفت سطح\n\n"
        "• `پروفایل تکیدویی` → روی کاربر ریپلای کن تا پروفایلش را ببینی\n\n"
        "• `جایزه روزانه` → هر 24 ساعت: 3 تا 20 تکیدو + 0 تا 7 امتیاز\n\n"
        "• `چیستان` → چیستان با مهلت 60 ثانیه؛ جایزه: 6 تا 12 تکیدو + 3 تا 7 امتیاز (کول‌داون: 30 دقیقه)\n\n"
        "• `گزارش` → با ریپلای روی پیام؛ گزارش تخلف برای ادمین کل (تا 750 کاراکتر)\n\n"
        "• `تاریخ` یا `ساعت` یا `زمان` → تاریخ و ساعت کامل شمسی، قمری و میلادی\n\n"
        "• `برترین ها` → 20 کاربر برتر با منشن و امتیاز\n\n"
        "• `فروشگاه تکیدویی` → آیتم‌های نبرد و جعبه‌های جایزه (از سطح 2)\n\n"
        "• `نیما ماچ کن` → ماچ عاشقانه یک کاربر رندوم (از سطح 2 😘)\n\n"
        "• `کمک` | `دستورات` | `راهنما` | `/help` → همین راهنما\n"
        "━━━━━━━━━━━━━\n"
        "🗽 ارز اصلی بات: تکیدو | سطح‌بندی بر اساس امتیاز، از 1 تا 50\n"
        "به زودی امکانات جدید در هر سطح اضافه می‌شود! 🤭"
    )
    api.send_message(msg["chat"]["id"], help_text, reply_to=msg["message_id"])


def progress_block(points: int) -> str:
    """نوار پیشرفت سطح بر اساس امتیاز باقی‌مانده تا سطح بعد."""
    cur = level_for_points(points)
    nxt, need = next_level_info(points)
    if not nxt:
        return (f"📊 پیشرفت سطح:\n"
                f"{'█' * 10} 100%\n"
                f"🏆 سطح {fa(MAX_LEVEL)} — بالاترین سطح!\n"
                f"⭐ {fa(points)}/{fa(points)}")
    base = LEVELS.get(cur, 0) if cur >= 2 else 0
    span = max(1, need - base)
    done = max(0, points - base)
    ratio = min(1.0, done / span)
    filled = min(10, round(ratio * 10))
    bar = "█" * filled + "░" * (10 - filled)
    return (f"📊 پیشرفت سطح:\n"
            f"{bar} {ratio * 100:.1f}%\n"
            f"📈 سطح {fa(cur)} → سطح {fa(nxt)}\n"
            f"⭐ {fa(points)}/{fa(need)}\n"
            f"🎯 {fa(need - points)} امتیاز تا سطح بعدی")


def send_profile(api, chat_id: int, uid: int, reply_to=None):
    u = db.get_user(uid)
    if not u:
        api.send_message(chat_id, "❌ این کاربر هنوز با من کار نکرده!", reply_to=reply_to)
        return
    caption = (
        f"🥋 پروفایل تکیدویی\n"
        f"━━━━━━━━━━━━━\n"
        f"👤 نام: {u['name'] or '-'}\n"
        f"🔗 یوزرنیم: {'@' + u['username'] if u['username'] else '-'}\n"
        f"🆔 آیدی عددی: {fa(u['id'])}\n"
        f"━━━━━━━━━━━━━\n"
        f"💰 تکیدو: {fa(u['takido'])}\n"
        f"⭐ امتیاز: {fa(u['points'])}\n"
        f"🎚 سطح: {fa(level_for_points(u['points']))}\n"
        f"{progress_block(u['points'])}\n"
        f"🥇 برد: {fa(u['wins'])} | 💀 باخت: {fa(u['losses'])}\n"
        f"📅 عضویت: {fa_date(u['created_at'])}\n"
        f"━━━━━━━━━━━━━\n"
        f"🗽 نیما تکیدو"
    )
    photo = api.get_profile_photo(uid)
    if photo:
        api.send_photo(chat_id, photo, caption, reply_to=reply_to)
    else:
        api.send_message(chat_id, caption + "\n(عکس پروفایلی پیدا نشد 🤷)", reply_to=reply_to)


# ---------- پیوی ----------

def handle_private(api, msg: dict, frm: dict):
    uid = frm["id"]
    chat_id = msg["chat"]["id"]
    text = msg.get("text") or ""
    t = normalize(text)

    if admin.is_admin(uid):
        if t in ("/start", "/panel"):
            db.del_state(str(uid))
            admin.open_panel(api, chat_id)
            return
        if t == "/cancel":
            db.del_state(str(uid))
            api.send_message(chat_id, "❌ عملیات لغو شد.")
            return
        if admin.handle_admin_text(api, chat_id, text):
            return
        api.send_message(chat_id,
                         "🛡 سردار، برای دیدن پنل مدیریت /start بزن یا یکی از عملیات‌ها را دنبال کن.")
        return

    # کاربر عادی
    if db.is_blocked(uid):
        blocked_reply(api, chat_id)
        return

    state = db.get_state(str(uid))
    if state and state[0] == "feedback":
        if t == "لغو":
            db.del_state(str(uid))
            api.send_message(chat_id, "❌ ثبت نظر لغو شد.")
            return
        db.del_state(str(uid))
        feedback = (text or "").strip()
        admin_msg = (f"📝 نظر جدید از کاربر\n━━━━━━━━━━━━━\n"
                     f"👤 نام: {display_name(frm)}\n"
                     f"🔗 یوزرنیم: {username_or_dash(frm)}\n"
                     f"🆔 آیدی عددی: {fa(uid)}\n"
                     f"📅 تاریخ: {fa_date()}\n"
                     f"━━━━━━━━━━━━━\n"
                     f"💬 {feedback[:3000]}")
        try:
            api.send_message(config.ADMIN_ID, admin_msg,
                             keyboard=[[btn("📨 پاسخ به کاربر", f"adm:reply:{uid}", style="primary")]])
            api.send_message(chat_id, "✅ نظرت برای ادمین کل ارسال شد! ممنون 🗽")
        except TGError:
            api.send_message(chat_id, "⚠️ ارسال نظر ناموفق بود! بعداً دوباره امتحان کن.")
        return

    if t in ("/start", "start"):
        send_welcome(api, chat_id, frm)
        return

    api.send_message(chat_id,
                     "🥋 این بات فقط داخل گروه‌ها فعالیت می‌کند!\n"
                     "برای شروع /start بزن و من را به گروهت اضافه کن 🗽")


def send_welcome(api, chat_id: int, frm: dict):
    name = display_name(frm)
    url = f"https://t.me/{api.bot_username}?startgroup=true"
    welcome = (
        f"🥋 سلام {name} عزیز!\n"
        f"به نیما تکیدو خوش اومدی! 🗽\n\n"
        f"من فقط داخل گروه‌ها فعالیت می‌کنم و این امکانات را دارم:\n\n"
        f"• 💰 کسب ارز تکیدو و امتیاز با دستور «نیما تکیدو»\n"
        f"• ⚔️ نبردهای تکیدویی هیجانی 1 دقیقه‌ای\n"
        f"• 🥋 پروفایل تکیدویی با عکس و آیدی عددی\n"
        f"• 🎖 سیستم سطح 1 تا 50، فروشگاه و جعبه‌های جایزه!\n\n"
        f"⬇️ از دکمه‌های رنگی پایین استفاده کن:"
    )
    api.send_message(chat_id, welcome, keyboard=[
        [btn("🟢 اضافه کردن به گپ", url=url, style="success"),
         btn("🟣 نظر دهی", callback="fb", style="primary")],
    ])


# ---------- کال‌بک‌ها ----------

def handle_callback(api, cb: dict):
    frm = cb.get("from")
    if not frm:
        return
    cid = cb["id"]
    data = cb.get("data", "")
    uid = frm["id"]
    msg = cb.get("message") or {}
    chat_id = msg.get("chat", {}).get("id")

    if data.startswith("adm:") or data.startswith("admrel:"):
        admin.handle_callback(cb, api)
        return

    # کاربر عادی: چک مسدودیت (به‌جز خود دکمه آزادسازی)
    if data != "rel" and db.is_blocked(uid):
        api.answer_callback(cid, BLOCKED_TEXT, alert=True)
        return

    if data == "fb":
        db.set_state(str(uid), "feedback", "")
        api.answer_callback(cid)
        api.send_message(chat_id or uid,
                         "📝 نظرت راجع به نیما تکیدو را بنویس و بفرست!\n"
                         "(برای لغو بنویس: لغو)")
        return

    if data == "rel":
        handle_release_request(api, cb)
        return

    if data.startswith("buy:"):
        shop.handle_buy(api, cb, data[4:])
        return

    if data == "bag":
        api.answer_callback(cid)
        api.send_message(chat_id or uid, shop.bag_text(uid))
        return

    if data == "shop:close":
        api.answer_callback(cid)
        try:
            api.edit_message(chat_id, msg.get("message_id"),
                             "🛍 فروشگاه بسته شد! هر وقت خواستی بنویس «فروشگاه تکیدویی» 🗽")
        except TGError:
            pass
        return

    api.answer_callback(cid)


def handle_release_request(api, cb: dict):
    cid = cb["id"]
    frm = cb["from"]
    uid = frm["id"]
    msg = cb.get("message") or {}
    chat_id = msg.get("chat", {}).get("id") or uid

    if not db.is_blocked(uid):
        api.answer_callback(cid, "تو مسدود نیستی! 😅", alert=True)
        return

    today = fa_date().split(" - ")[0]
    u = db.get_user(uid)
    if u and u.get("last_release_req") == today:
        api.answer_callback(cid, "⏳ امروز قبلاً درخواست دادی! فردا دوباره امتحان کن.", alert=True)
        return
    db.set_last_release_date(uid, today)

    blocked_until = u["blocked_until"] if u else 0
    req_text = (f"🔓 درخواست آزادسازی\n━━━━━━━━━━━━━\n"
                f"👤 نام: {display_name(frm)}\n"
                f"🔗 یوزرنیم: {username_or_dash(frm)}\n"
                f"🆔 آیدی عددی: {fa(uid)}\n"
                f"⛔️ مسدود تا: {fa_date(blocked_until)}\n"
                f"📅 تاریخ درخواست: {fa_date()}")
    api.send_message(config.ADMIN_ID, req_text, keyboard=[
        [btn("✅ آزادسازی", f"admrel:ok:{uid}", style="success"),
         btn("❌ رد کردن", f"admrel:no:{uid}", style="danger")],
    ])
    api.answer_callback(cid, "✅ درخواستت برای ادمین کل ارسال شد!")
    api.send_message(chat_id, "✅ درخواست آزادسازی برای ادمین کل ارسال شد. منتظر جواب باش!")
