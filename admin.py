# -*- coding: utf-8 -*-
"""پنل ادمین کل نیما تکیدو — همه‌چیز با آیدی عددی، دکمه‌ها در شبکه ۳×۳."""
import json
import re

import config
import db
from tg import btn, fa, fa_date, now_tz, TGError

# ---------- صفحه‌کلید پنل (شبکه ۳ ستونی) ----------
ADMIN_KEYBOARD = [
    [btn("🛡 اطلاعات کاربر", "adm:info", style="primary"),
     btn("💰 افزودن تکیدو", "adm:addtak", style="success"),
     btn("⭐ افزودن امتیاز", "adm:addpts", style="success")],
    [btn("⛔️ مسدود کردن", "adm:block", style="danger"),
     btn("⛓ زندان کاربر", "adm:jail", style="danger"),
     btn("🕊 آزادسازی همه مجازات", "adm:free", style="success")],
    [btn("♻️ ریست کاربر", "adm:reset", style="danger"),
     btn("📨 پیام به کاربر", "adm:msg", style="primary"),
     btn("🗄 دیتابیس بات", "adm:db", style="primary")],
    [btn("📊 آمار بات", "adm:stats", style="primary"),
     btn("📋 لیست مسدودها", "adm:blist", style="danger"),
     btn("⛓ لیست زندانی‌ها", "adm:jlist", style="danger")],
    [btn("❌ بستن پنل", "adm:close", style="danger")],
]

PANEL_TITLE = ("🛡 پنل مدیریت نیما تکیدو 🗽\n"
               "━━━━━━━━━━━━━\n"
               "سلام سردار! یکی از گزینه‌ها را انتخاب کن:\n"
               "همه عملیات‌ها با «آیدی عددی کاربر» انجام می‌شود.")

# فلوهای چندمرحله‌ای ادمین: نام فلو → پرامپت‌های مرحله‌به‌مرحله
FLOWS = {
    "info":  ["🛡 آیدی عددی کاربر را بفرست:"],
    "addtak": ["💰 آیدی عددی کاربر را بفرست:", "💰 چند تکیدو اضافه شود؟ (عدد؛ برای کم کردن از منفی استفاده کن، مثل -۵)"],
    "addpts": ["⭐ آیدی عددی کاربر را بفرست:", "⭐ چند امتیاز اضافه شود؟ (عدد؛ برای کم کردن از منفی استفاده کن)"],
    "block": ["⛔️ آیدی عددی کاربر را بفرست:",
              "⛔️ مدت مسدودیت را بفرست:\nمثال: 30 دقیقه | 2 ساعت | 3 روز | 1 هفته | 2 ماه"],
    "jail":  ["⛓ آیدی عددی کاربر را بفرست:"],
    "free":  ["🕊 آیدی عددی کاربر را بفرست:"],
    "reset": ["♻️ آیدی عددی کاربر را بفرست:", "⚠️ مطمئنی؟ حساب کاربر کامل صفر می‌شود!\nبرای تایید بنویس: تایید"],
    "msg":   ["📨 آیدی عددی کاربر را بفرست:", "📨 متن پیام برای کاربر را بفرست:"],
    "reply": ["📨 متن پاسخ به کاربر را بفرست:"],
}


def is_admin(uid: int) -> bool:
    return uid == config.ADMIN_ID


def open_panel(api, chat_id: int):
    api.send_message(chat_id, PANEL_TITLE, keyboard=ADMIN_KEYBOARD)


# ---------- تبدیل مدت زمان فارسی به ثانیه ----------
UNITS = {
    "دقیقه": 60, "دقیقه‌ای": 60, "مین": 60,
    "ساعت": 3600, "ساعتی": 3600,
    "روز": 86400, "روزی": 86400,
    "هفته": 604800, "هفته‌ای": 604800,
    "ماه": 2592000, "ماهی": 2592000,
}
WORD_NUMBERS = {
    "یک": 1, "دو": 2, "سه": 3, "چهار": 4, "پنج": 5, "شش": 6,
    "هفت": 7, "هشت": 8, "نه": 9, "ده": 10, "بیست": 20, "سی": 30,
}
FA_DIG = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def parse_duration(text: str):
    """مثل «2 ساعت»، «۳۰ دقیقه»، «دو روز» یا فقط عدد (دقیقه). خروجی: ثانیه یا None."""
    t = (text or "").strip().lower().translate(FA_DIG).replace("‌", " ")
    t = re.sub(r"\s+", " ", t)
    m = re.match(r"^-?\d+$", t)
    if m:
        n = int(t)
        return n * 60 if n > 0 else None
    m = re.match(r"^(\d+|یک|دو|سه|چهار|پنج|شش|هفت|هشت|نه|ده|بیست|سی)\s+(\S+)$", t)
    if not m:
        return None
    num = WORD_NUMBERS.get(m.group(1)) or (int(m.group(1)) if m.group(1).isdigit() else None)
    unit = UNITS.get(m.group(2))
    if not num or not unit:
        return None
    return num * unit


def human_dur(seconds: int) -> str:
    from tg import fmt_duration
    return fmt_duration(seconds)


# ---------- اطلاع‌رسانی به کاربر (۱۰۰٪) ----------
def notify_user(api, uid: int, text: str):
    """اول پیوی کاربر؛ اگر نشد، در آخرین گروهی که کاربر بود."""
    try:
        api.send_message(uid, text)
        return True
    except TGError:
        u = db.get_user(uid)
        if u and u.get("last_group"):
            try:
                api.send_message(u["last_group"], text, reply_to=None)
                return True
            except TGError:
                pass
    return False


def _fail(api, chat_id, why):
    api.send_message(chat_id, f"❌ {why}")


# ---------- اعمال اکشن‌های ادمین ----------
def apply_action(api, chat_id: int, flow: str, target_id: int, param: str = None):
    u = db.get_user(target_id)
    if flow != "reply" and u is None:
        _fail(api, chat_id, "کاربری با این آیدی پیدا نشد! (باید اول در گروه با بات کار کرده باشد)")
        return

    if flow == "info":
        blocked_until = u["blocked_until"]
        info = (f"🛡 اطلاعات کاربر\n━━━━━━━━━━━━━\n"
                f"👤 نام: {u['name'] or '-'}\n"
                f"🔗 یوزرنیم: {'@' + u['username'] if u['username'] else '-'}\n"
                f"🆔 آیدی عددی: {fa(target_id)}\n"
                f"━━━━━━━━━━━━━\n"
                f"💰 تکیدو: {fa(u['takido'])}\n"
                f"⭐ امتیاز: {fa(u['points'])}\n"
                f"🎚 سطح: {fa(level_of(u['points']))}\n"
                f"🥇 برد: {fa(u['wins'])} | 💀 باخت: {fa(u['losses'])}\n"
                f"📅 عضویت: {fa_date(u['created_at'])}\n"
                f"━━━━━━━━━━━━━\n"
                f"⛔️ مسدود: {'تا ' + fa_date(blocked_until) if blocked_until and blocked_until > now_tz().timestamp() else 'خیر'}\n"
                f"⛓ زندان: {'بله' if u['is_jailed'] else 'خیر'}\n"
                f"👥 آخرین گروه: {fa(u['last_group']) if u['last_group'] else '-'}")
        api.send_message(chat_id, info)
        return

    if flow == "addtak":
        amount = parse_amount(param)
        if amount is None:
            _fail(api, chat_id, "عدد نامعتبر است!")
            return
        bal = db.add_takido(target_id, amount)
        api.send_message(chat_id, f"✅ {fa(amount)} تکیدو به کاربر {fa(target_id)} اضافه شد.\n💰 موجودی جدید: {fa(bal)}")
        notify_user(api, target_id,
                    f"💰 ادمین کل {fa(amount)} تکیدو به حساب تو اضافه کرد!\n"
                    f"💰 موجودی فعلی: {fa(bal)}\n\nنیما تکیدو 🗽")
        return

    if flow == "addpts":
        amount = parse_amount(param)
        if amount is None:
            _fail(api, chat_id, "عدد نامعتبر است!")
            return
        pts, lvl = db.add_points(target_id, amount)
        api.send_message(chat_id, f"✅ {fa(amount)} امتیاز به کاربر {fa(target_id)} اضافه شد.\n⭐ امتیاز جدید: {fa(pts)} | 🎚 سطح: {fa(lvl)}")
        notify_user(api, target_id,
                    f"⭐ ادمین کل {fa(amount)} امتیاز به تو داد!\n"
                    f"⭐ امتیاز فعلی: {fa(pts)} | 🎚 سطح: {fa(lvl)}\n\nنیما تکیدو 🗽")
        return

    if flow == "block":
        dur = parse_duration(param)
        if dur is None:
            _fail(api, chat_id, "مدت نامعتبر است! مثل: 30 دقیقه | 2 ساعت | 3 روز")
            return
        until = now_tz().timestamp() + dur
        db.block_user(target_id, until)
        api.send_message(chat_id, f"✅ کاربر {fa(target_id)} برای {human_dur(dur)} مسدود شد.\n⏳ تا: {fa_date(until)}")
        notify_user(api, target_id,
                    f"⛔️ ادمین کل تو را برای {human_dur(dur)} مسدود کرد!\n"
                    f"⏳ تا: {fa_date(until)}\n\nدر این مدت هیچ دستوری برایت کار نمی‌کند.")
        return

    if flow == "jail":
        db.set_jail(target_id, True)
        api.send_message(chat_id, f"✅ کاربر {fa(target_id)} زندانی شد!\n⛓ دستورات «نیما تکیدو» و «نبرد تکیدویی» برایش غیرفعال است.")
        notify_user(api, target_id,
                    "⛓ ادمین کل تو را زندانی کرد!\n"
                    "تا آزاد شدن، برخی دستورات مثل نیما تکیدو و نبرد تکیدویی برایت کار نمی‌کند.")
        return

    if flow == "free":
        db.release_all(target_id)
        api.send_message(chat_id, f"✅ کاربر {fa(target_id)} از همه مجازات‌ها (مسدودی و زندان) آزاد شد!")
        notify_user(api, target_id,
                    "🕊 ادمین کل تو را از همه مجازات‌ها آزاد کرد!\nهمه دستورات دوباره فعاله. حواست را جمع کن!")
        return

    if flow == "reset":
        db.reset_user(target_id)
        api.send_message(chat_id, f"✅ کاربر {fa(target_id)} کامل ریست شد!\n(تکیدو، امتیاز، برد/باخت و مجازات‌ها همگی صفر شدند)")
        notify_user(api, target_id,
                    "♻️ ادمین کل حساب تکیدویی تو را ریست کرد!\nاز صفر شروع کن و دوباره بجنگ! 🥋")
        return

    if flow == "msg":
        if not param:
            _fail(api, chat_id, "متن پیام خالی است!")
            return
        sent = notify_user(api, target_id, f"📨 پیام ادمین کل:\n\n{param}")
        api.send_message(chat_id, "✅ پیام به کاربر ارسال شد!" if sent else "⚠️ ارسال ناموفق بود (کاربر بات را استارت نکرده).")
        return

    if flow == "reply":
        sent = notify_user(api, target_id, f"📨 پاسخ ادمین کل به نظر تو:\n\n{param}")
        api.send_message(chat_id, "✅ پاسخ ارسال شد!" if sent else "⚠️ ارسال ناموفق بود (کاربر بات را استارت نکرده).")
        return


def parse_amount(text: str):
    t = (text or "").strip().translate(FA_DIG)
    if re.match(r"^-?\d+$", t):
        return int(t)
    return None


def level_of(points: int) -> int:
    from levels import level_for_points
    return level_for_points(points)


# ---------- متن‌های آماری ----------
def stats_text() -> str:
    s = db.stats()
    return (f"📊 آمار نیما تکیدو\n━━━━━━━━━━━━━\n"
            f"👥 کاربران: {fa(s['users'])}\n"
            f"💰 مجموع تکیدوها: {fa(s['takido'])}\n"
            f"⭐ مجموع امتیازها: {fa(s['points'])}\n"
            f"⚔️ کل نبردها: {fa(s['battles'])}\n"
            f"⛔️ مسدودهای فعلی: {fa(s['blocked'])}\n"
            f"⛓ زندانی‌های فعلی: {fa(s['jailed'])}")


# ---------- مدیریت فلوها ----------
def start_flow(api, chat_id: int, flow: str, target_id: int = None):
    """شروع یک فلو؛ اگر target_id داده شده (مثل reply) مستقیم مرحله دوم."""
    steps = FLOWS[flow]
    if target_id is not None:
        db.set_state(chat_id, "adm_flow", json.dumps({"flow": flow, "step": 1, "target": target_id}))
        api.send_message(chat_id, steps[1] if len(steps) > 1 else steps[0])
        return
    db.set_state(chat_id, "adm_flow", json.dumps({"flow": flow, "step": 0}))
    api.send_message(chat_id, steps[0])


def handle_admin_text(api, chat_id: int, text: str):
    """ادمین در پیوی متنی فرستاده؛ اگر در فلو هستیم پردازش کن. خروجی: True اگر مصرف شد."""
    state = db.get_state(chat_id)
    if not state or state[0] != "adm_flow":
        return False
    try:
        data = json.loads(state[1])
    except json.JSONDecodeError:
        db.del_state(chat_id)
        return False
    flow, step, target = data.get("flow"), data.get("step", 0), data.get("target")
    steps = FLOWS.get(flow)
    if not steps:
        db.del_state(chat_id)
        return False

    if step == 0:  # انتظار آیدی عددی
        uid = parse_amount(text)
        if uid is None or uid <= 0:
            _fail(api, chat_id, "آیدی عددی نامعتبر است! دوباره بفرست یا /cancel بزن.")
            return True
        if len(steps) > 1:  # فلو چندمرحله‌ای؛ پارامتر بعدی لازم است
            data["step"], data["target"] = 1, uid
            db.set_state(chat_id, "adm_flow", json.dumps(data))
            api.send_message(chat_id, steps[1])
        else:  # فلو تک‌مرحله‌ای؛ همین حالا اجرا کن
            db.del_state(chat_id)
            apply_action(api, chat_id, flow, uid)
        return True

    # مرحله آخر
    db.del_state(chat_id)
    if flow == "reset" and (text or "").strip() != "تایید":
        api.send_message(chat_id, "❌ ریست لغو شد.")
        return True
    apply_action(api, chat_id, flow, target, text)
    return True


# ---------- کال‌بک‌های ادمین ----------
def handle_callback(cb: dict, api):
    cid = cb["id"]
    data = cb.get("data", "")
    from_user = cb["from"]
    msg = cb.get("message") or {}
    chat_id = msg.get("chat", {}).get("id")

    if not is_admin(from_user["id"]):
        api.answer_callback(cid, "این پنل فقط برای ادمین کل است!", alert=True)
        return

    if data == "adm:close":
        try:
            api.edit_message(chat_id, msg["message_id"], "پنل مدیریت بسته شد. برای باز کردن دوباره /start بزن.")
        except TGError:
            pass
        api.answer_callback(cid)
        return

    if data == "adm:db":
        api.answer_callback(cid, "در حال آماده‌سازی...")
        send_database(api, chat_id)
        return

    if data == "adm:stats":
        api.answer_callback(cid)
        api.send_message(chat_id, stats_text())
        return

    if data == "adm:blist":
        api.answer_callback(cid)
        _send_list(api, chat_id, "blocked")
        return

    if data == "adm:jlist":
        api.answer_callback(cid)
        _send_list(api, chat_id, "jailed")
        return

    if data.startswith("adm:") and data[4:] in FLOWS:
        api.answer_callback(cid)
        start_flow(api, chat_id, data[4:])
        return

    if data.startswith("adm:reply:"):
        uid = int(data.split(":")[2])
        api.answer_callback(cid)
        start_flow(api, chat_id, "reply", target_id=uid)
        return

    if data.startswith("admrel:"):
        _, act, uid_s = data.split(":")
        uid = int(uid_s)
        api.answer_callback(cid)
        if act == "ok":
            db.release_all(uid)
            notify_user(api, uid, "🕊 ادمین کل درخواست آزادسازی تو را قبول کرد و تو را آزاد ساخت!\nدیگه قانون‌شکنی نکن! 😌")
            api.send_message(chat_id, f"✅ کاربر {fa(uid)} آزاد شد.")
        else:
            notify_user(api, uid, "❌ ادمین کل درخواست آزادسازی تو را رد کرد.\nصبر کن تا مدت مسدودیت تمام شود.")
            api.send_message(chat_id, f"❌ درخواست کاربر {fa(uid)} رد شد.")
        try:
            api.edit_message(chat_id, msg["message_id"],
                             msg.get("text", "درخواست آزادسازی") + "\n\n✅ بررسی شد.")
        except TGError:
            pass
        return

    api.answer_callback(cid)


def _send_list(api, chat_id: int, which: str):
    rows = db.list_by(which)
    if not rows:
        api.send_message(chat_id, "لیست خالی است! ✌️")
        return
    lines = []
    for r in rows[:30]:
        extra = f" | ⏳ تا {fa_date(r['blocked_until'])}" if which == "blocked" else ""
        lines.append(f"• {r['name'] or '-'} | 🆔 {fa(r['id'])}{extra}")
    title = "📋 لیست مسدودها:" if which == "blocked" else "⛓ لیست زندانی‌ها:"
    api.send_message(chat_id, title + "\n" + "\n".join(lines))


# ---------- دیتابیس ----------
def send_database(api, chat_id: int):
    import os
    path = config.DB_PATH
    if not os.path.exists(path):
        api.send_message(chat_id, "❌ فایل دیتابیس هنوز ساخته نشده!")
        return
    with open(path, "rb") as f:
        data = f.read()
    api.send_document(chat_id, data, "taekwondo.db",
                      f"🗄 دیتابیس نیما تکیدو\n📅 {fa_date()}\n📦 حجم: {fa(len(data))} بایت")
