# -*- coding: utf-8 -*-
"""بازی‌ها و دستورات سرگرمی نیما تکیدو — چیستان، تاریخ، ماچ، برترین‌ها، روزانه."""
import random
import threading
import time

import config
import db
import riddles
import shop
from levels import level_for_points
from tg import fa, fa_date, fmt_duration, now_tz, TGError

# ---------- چیستان ----------
# چیستان فعال هر چت: {chat_id: {"mid", "answer", "solved", "timer"}}
_active_riddles = {}
_riddle_lock = threading.Lock()


def _mask(answer: str) -> str:
    """ماسک جواب: حرف اول + یک حرف رندوم دیگر نمایان، بقیه با «-» به تعداد خود حروف."""
    letters = [i for i, ch in enumerate(answer) if ch.isalpha()]
    reveal = {letters[0]}
    if len(letters) >= 4:
        reveal.add(random.choice(letters[1:]))
    out = []
    for i, ch in enumerate(answer):
        if i in reveal:
            out.append(ch)
        elif ch.isalpha():
            out.append("-")
        else:
            out.append(ch)  # فاصله/نیم‌فاصله سر جای خودش
    return "".join(out)


def _norm_answer(text: str) -> str:
    t = (text or "").strip().lower()
    t = t.replace("ي", "ی").replace("ك", "ک")
    for junk in (" ", "\u200c", "ـ", ".", "،", "!", "?", "؟", '"', "'", "-", "(", ")"):
        t = t.replace(junk, "")
    return t


def cmd_riddle(msg: dict, api, bot_id: int):
    """دستور «چیستان» — چیستان با مهلت ۶۰ ثانیه."""
    chat_id = msg["chat"]["id"]
    uid = msg["from"]["id"]
    name = msg["from"].get("first_name") or "کاربر"

    remain = db.get_cooldown(uid, "riddle")
    if remain:
        api.send_message(chat_id,
                         f"⏳ {name} کول‌داون چیستان فعاله! بعد از {fmt_duration(remain)} دوباره امتحان کن.",
                         reply_to=msg["message_id"])
        return

    with _riddle_lock:
        if chat_id in _active_riddles and not _active_riddles[chat_id]["solved"]:
            api.send_message(chat_id,
                             "🧩 اول چیستان فعلی این گروه تمام شود! روی پیام چیستان جواب بده.",
                             reply_to=msg["message_id"])
            return

    q, answer, diff = riddles.pick_random()
    mask = _mask(answer)
    diff_name = {1: "آسان", 2: "متوسط", 3: "سخت"}[diff]

    text = (f"🧩 چیستان ({diff_name})\n"
            f"━━━━━━━━━━━━━\n"
            f"❓ {q}\n\n"
            f"🔤 {mask}\n\n"
            f"⏰ مهلت پاسخ: 60 ثانیه\n"
            f"🎁 جایزه درست جواب دادن: 6 تا 12 تکیدو و 3 تا 7 امتیاز\n\n"
            f"📝 برای پاسخ، روی همین پیام ریپلای کن و جواب را بنویس!")
    sent = api.send_message(chat_id, text, reply_to=msg["message_id"])

    state = {"mid": sent["message_id"], "answer": answer, "solved": False, "by": uid, "name": name}
    with _riddle_lock:
        _active_riddles[chat_id] = state
    db.set_cooldown(uid, "riddle", config.RIDDLE_COOLDOWN)
    timer = threading.Timer(config.RIDDLE_TIME, _riddle_timeout, args=(api, chat_id, state))
    timer.daemon = True
    timer.start()


def _riddle_timeout(api, chat_id: int, state: dict):
    time.sleep(0.2)
    if state.get("solved"):
        return
    with _riddle_lock:
        if _active_riddles.get(chat_id) is state:
            _active_riddles.pop(chat_id, None)
    if not state.get("solved"):
        try:
            api.send_message(chat_id,
                             f"⏰ مهلت 60 ثانیه‌ای چیستان تموم شد!\n\n"
                             f"❓ جواب درست: {state['answer']} 🗿\n\n"
                             f"بار بعدی شانست بیشتره! دوباره بنویس «چیستان» 🍀")
        except TGError:
            pass


def riddle_answer(msg: dict, api):
    """پاسخ کاربر با ریپلای روی پیام چیستان — فقط جواب درست پاسخ داده می‌شود."""
    chat_id = msg["chat"]["id"]
    state = _active_riddles.get(chat_id)
    if not state or state["solved"]:
        return False
    if (msg.get("reply_to_message") or {}).get("message_id") != state["mid"]:
        return False
    text = (msg.get("text") or "").strip()
    if not text:
        return False
    if _norm_answer(text) != _norm_answer(state["answer"]):
        return True  # جواب غلط: طبق قانون هیچ جوابی نمی‌دهیم

    state["solved"] = True
    with _riddle_lock:
        if _active_riddles.get(chat_id) is state:
            _active_riddles.pop(chat_id, None)

    uid = msg["from"]["id"]
    name = msg["from"].get("first_name") or "کاربر"
    t = random.randint(config.RIDDLE_TAKIDO_MIN, config.RIDDLE_TAKIDO_MAX)
    p = random.randint(config.RIDDLE_POINTS_MIN, config.RIDDLE_POINTS_MAX)
    before_level = level_for_points(db.get_user(uid)["points"])
    db.ensure_user(uid, name, msg["from"].get("username", ""), chat_id)
    db.add_takido(uid, t)
    pts, after_level = db.add_points(uid, p)

    reply = (f"🎉 درست گفتی {name}! 🗿\n\n"
             f"✅ جواب: {state['answer']}\n\n"
             f"🎁 جایزه: {fa(t)} تکیدو 💰 و {fa(p)} امتیاز ⭐\n"
             f"💰 تکیدو: {fa(db.get_user(uid)['takido'])} | ⭐ امتیاز: {fa(pts)} | "
             f"🎚 سطح: {fa(after_level)}")
    if after_level > before_level:
        reply += f"\n\n🎖 ترفیع سطح! {name} به سطح {after_level} رسید!"
    api.send_message(chat_id, reply, reply_to=msg["message_id"])
    return True


# ---------- تاریخ/ساعت/زمان (شمسی + قمری + میلادی) ----------

_WEEKDAY_FA = {0: "دوشنبه", 1: "سه‌شنبه", 2: "چهارشنبه", 3: "پنجشنبه",
               4: "جمعه", 5: "شنبه", 6: "یکشنبه"}

HIJRI_MONTHS = ["محرم", "صفر", "ربیع‌الاول", "ربیع‌الثانی", "جمادی‌الاول",
                "جمادی‌الثانی", "رجب", "شعبان", "رمضان", "شوال",
                "ذی‌القعده", "ذی‌الحجه"]


def date_text() -> str:
    dt = now_tz()
    weekday = _WEEKDAY_FA[dt.weekday()]
    lines = ["🗓 تاریخ و ساعت کامل 🗽", "━━━━━━━━━━━━━",
             f"⏰ ساعت تهران: {dt.strftime('%H:%M:%S')}",
             f"📅 روز هفته: {weekday}"]
    try:
        import jdatetime
        jd = jdatetime.date.fromgregorian(date=dt.date())
        month_fa = jdatetime.date.j_months_fa[jd.month - 1]
        lines.append(f"🇮🇷 شمسی: {jd.year}/{jd.month:02d}/{jd.day:02d} "
                     f"| ماه {month_fa} | {weekday}")
    except Exception:
        pass
    try:
        from hijridate import Gregorian
        hj = Gregorian(dt.year, dt.month, dt.day).to_hijri()
        month_fa = HIJRI_MONTHS[hj.month - 1]
        lines.append(f"🌙 قمری: {hj.year}/{hj.month:02d}/{hj.day:02d} "
                     f"| ماه {month_fa} | {weekday}")
    except Exception:
        pass
    lines.append(f"🌍 میلادی: {dt.strftime('%Y/%m/%d')}")
    lines.append("━━━━━━━━━━━━━")
    lines.append("📡 منطقه زمانی: Asia/Tehran (UTC+3:30)")
    lines.append("🗽 نیما تکیدو")
    return "\n".join(lines)


# ---------- نیما ماچ کن ----------

KISS_LINES = [
    "رویش را بوسید و قلبش را تکان داد! 😘😍",
    "این ماچ از طرف نیما تکیدو، پر از انرژی مثبت بود! 😘✨",
    "محکم و عاشقانه؛ بقیه گروه حسودیشان شد! 😍😘",
    "یک بوسه تکیدویی برای آدم محبوب گروه! 😘🗽",
    "قلبش تندتر از ضرب آپ چاگی زد! 😍😘",
    "این ماچ گرم‌تر از آتش نیواد بود! 😘🔥",
    "عشق تکیدویی یعنی همین لحظه‌ها! 😍🗽",
    "گروه یک‌لحظه ساکت شد و بعد همه خندیدند! 😘😄",
    "کف سکو لرزید؛ این ماچ قهرمانی بود! 😍🥋",
    "حتی داور هم لبخند زد؛ عشق پیروز شد! 😘🥇",
]


def cmd_kiss(msg: dict, api, bot_id: int):
    """دستور «نیما ماچ کن» — ماچ رندوم یک کاربر گروه (از سطح ۲)."""
    chat_id = msg["chat"]["id"]
    uid = msg["from"]["id"]
    name = msg["from"].get("first_name") or "کاربر"
    u = db.get_user(uid)
    level = level_for_points(u["points"]) if u else 1
    if level < config.KISS_MIN_LEVEL:
        api.send_message(chat_id,
                         f"😘 دستور «نیما ماچ کن» در سطح {config.KISS_MIN_LEVEL} باز می‌شود!\n"
                         f"فعلاً سطحت {level} است؛ کمی دیگر نبرده بجنگ!",
                         reply_to=msg["message_id"])
        return
    remain = db.get_cooldown(uid, "kiss")
    if remain:
        api.send_message(chat_id,
                         f"⏳ {name} کول‌داون ماچ فعاله! بعد از {fmt_duration(remain)} دوباره امتحان کن.",
                         reply_to=msg["message_id"])
        return

    # همه اعضای ثبت‌شده این گروه، به‌جز فرستنده و خود بات
    pool = [x for x in db.group_members(chat_id) if x["id"] not in (uid, bot_id)]
    if not pool:
        api.send_message(chat_id, "🫥 فعلاً کسی در گروه نیست که ماچ کنی! بچه‌ها اول نیما تکیدو بزنن.",
                         reply_to=msg["message_id"])
        return
    target = random.choice(pool)
    db.set_cooldown(uid, "kiss", config.KISS_COOLDOWN)

    tname = target["name"] or "کاربر"
    mention = f'<a href="tg://user?id={target["id"]}">{tname}</a>'
    line = random.choice(KISS_LINES)
    text = f"{name} 😘 {mention} را محکم ماچ کرد!\n\n{line}"
    api.send_message(chat_id, text, parse_mode="HTML", reply_to=msg["message_id"])


# ---------- برترین‌ها ----------

MEDALS = ["🥇", "🥈", "🥉"]


def top_text() -> str:
    rows = db.top_users(20)
    if not rows:
        return "🏆 هنوز کسی امتیازی نگرفته! اولین قهرمان باش: بنویس «نیما تکیدو»"
    lines = ["🏆 برترین های نیما تکیدو 🗽", "━━━━━━━━━━━━━"]
    for i, r in enumerate(rows):
        medal = MEDALS[i] if i < 3 else f"{fa(i + 1)}."
        name = r["name"] or "کاربر"
        mention = f'<a href="tg://user?id={r["id"]}">{name}</a>'
        lines.append(f"{medal} {mention} | ⭐ {fa(r['points'])} امتیاز | 💰 {fa(r['takido'])} تکیدو | "
                     f"🎚 سطح {level_for_points(r['points'])}")
    lines.append("━━━━━━━━━━━━━")
    lines.append("قلب‌های طلایی برای قهرمان‌ها! ❤️🗽")
    return "\n".join(lines)


# ---------- جایزه روزانه ----------

def cmd_daily(msg: dict, api):
    chat_id = msg["chat"]["id"]
    uid = msg["from"]["id"]
    name = msg["from"].get("first_name") or "کاربر"
    db.ensure_user(uid, name, msg["from"].get("username", ""), chat_id)
    u = db.get_user(uid)
    last = u.get("last_daily") or 0
    remain = int(last + config.DAILY_COOLDOWN - time.time())
    if remain > 0:
        nxt = fa_date(last + config.DAILY_COOLDOWN)
        api.send_message(chat_id,
                         f"⏳ {name} جایزه روزانه‌ات را قبلاً گرفتی!\n"
                         f"🕒 بعد از {fmt_duration(remain)} دوباره می‌توانی بزنی (ساعت {nxt}).",
                         reply_to=msg["message_id"])
        return
    t = random.randint(config.DAILY_TAKIDO_MIN, config.DAILY_TAKIDO_MAX)
    p = random.randint(config.DAILY_POINTS_MIN, config.DAILY_POINTS_MAX)
    before_level = level_for_points(u["points"])
    db.add_takido(uid, t)
    pts, after_level = db.add_points(uid, p)
    db.set_daily_now(uid)

    text = (f"🎁 جایزه روزانه {name}!\n"
            f"━━━━━━━━━━━━━\n"
            f"💰 {fa(t)} تکیدو\n"
            f"⭐ {fa(p)} امتیاز\n"
            f"━━━━━━━━━━━━━\n"
            f"💰 تکیدو: {fa(db.get_user(uid)['takido'])} | ⭐ امتیاز: {fa(pts)} | "
            f"🎚 سطح: {fa(after_level)}\n"
            f"📆 فردا دوباره بیا! 🗽")
    if after_level > before_level:
        text += f"\n\n🎖 ترفیع سطح! {name} به سطح {after_level} رسید!"
    api.send_message(chat_id, text, reply_to=msg["message_id"])
