# -*- coding: utf-8 -*-
"""موتور نبرد تکیدویی — نبرد یک‌دقیقه‌ای با روایت مرحله‌ای هر ۱۵ ثانیه."""
import random
import threading
import time

import config
import db
import events
import shop
from levels import level_for_points
from tg import fa, fmt_duration, TGError

# مبارزانی که همین حالا در یک نبرد فعال هستند
active = set()
_active_lock = threading.Lock()

STAGE_NAMES = ["شروع", "رو در رو", "اوج فشار", "ثانیه‌های پایانی"]


def _display_name(u) -> str:
    return (u.get("first_name") or u.get("full_name")
            or ("@" + u["username"] if u.get("username") else "کاربر"))


def cmd_battle(msg: dict, api, bot_id: int):
    """دستور «نبرد تکیدویی» — باید روی کاربر دیگر ریپلای شده باشد."""
    chat_id = msg["chat"]["id"]
    sender = msg["from"]
    uid = sender["id"]
    name_a = _display_name(sender)

    reply = msg.get("reply_to_message")
    if not reply or not reply.get("from"):
        api.send_message(chat_id,
                         "⚠️ برای شروع نبرد باید روی کاربر مورد نظر ریپلای کنی!\n"
                         "مثال: روی پیامش ریپلای کن و بنویس «نبرد تکیدویی»",
                         reply_to=msg["message_id"])
        return
    target = reply["from"]
    tid = target["id"]

    if tid == bot_id:
        api.send_message(chat_id, "🤖 نمی‌تونی با من نبرد کنی! روی یک کاربر دیگر ریپلای کن.",
                         reply_to=msg["message_id"])
        return
    if tid == uid:
        api.send_message(chat_id, "😅 نمی‌تونی با خودت نبرد کنی! روی کاربر دیگری ریپلای کن.",
                         reply_to=msg["message_id"])
        return

    remain = db.get_cooldown(uid, "battle")
    if remain:
        api.send_message(chat_id,
                         f"⏳ {name_a} کول‌داون نبرد فعاله! بعد از {fmt_duration(remain)} دوباره امتحان کن.",
                         reply_to=msg["message_id"])
        return

    db.ensure_user(tid, _display_name(target),
                   target.get("username", ""), chat_id)
    if db.is_blocked(tid):
        api.send_message(chat_id, "⛔️ این کاربر مسدود شده و نمی‌تواند در نبرد شرکت کند!",
                         reply_to=msg["message_id"])
        return

    with _active_lock:
        if uid in active or tid in active:
            api.send_message(chat_id, "⏳ یکی از مبارزان در حال یک نبرد دیگر است! کمی صبر کن.",
                             reply_to=msg["message_id"])
            return
        active.add(uid)
        active.add(tid)

    # کول‌داون برای هر دو مبارز از لحظه شروع ثبت می‌شود
    db.set_cooldown(uid, "battle", config.BATTLE_COOLDOWN)
    db.set_cooldown(tid, "battle", config.BATTLE_COOLDOWN)

    name_b = _display_name(target)
    thread = threading.Thread(target=_run_battle,
                              args=(api, chat_id, msg["message_id"],
                                    uid, name_a, tid, name_b),
                              daemon=True)
    thread.start()


def _power_of(uid: int):
    """قدرت مبارز: مصرف بهترین آیتم + آیتم‌های دائمی. خروجی (درصد، نام آیتم)."""
    boost, item_name = shop.use_battle_item(uid)
    return boost, item_name


def _run_battle(api, chat_id, reply_to, uid, name_a, tid, name_b):
    try:
        boost_a, item_a = _power_of(uid)
        boost_b, item_b = _power_of(tid)
        _battle(api, chat_id, reply_to, uid, name_a, tid, name_b,
                boost_a, item_a, boost_b, item_b)
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        with _active_lock:
            active.discard(uid)
            active.discard(tid)


def _battle(api, chat_id, reply_to, uid, name_a, tid, name_b,
            boost_a=0, item_a=None, boost_b=0, item_b=None):
    """اجرای نبرد: پیام شروع + ویرایش هر ۱۵ ثانیه + اعلام نتیجه در دقیقه ۱."""
    e1 = events.render(random.choice(events.STAGE1), name_a, name_b)
    head = f"🟥 {name_a}  🆚  🟦 {name_b}"
    gear = ""
    if boost_a or boost_b:
        gear_lines = []
        if boost_a and item_a:
            gear_lines.append(f"🛡 {name_a}: {item_a} (+{boost_a}% قدرت)")
        if boost_b and item_b:
            gear_lines.append(f"🛡 {name_b}: {item_b} (+{boost_b}% قدرت)")
        gear = "\n" + "\n".join(gear_lines) + "\n"
    text = (f"⚔️ نبرد تکیدویی شروع شد!\n\n{head}\n{gear}\n━━━━━━━━━━━━━\n"
            f"🥋 {e1}\n\n⏱ مرحله 1 از 4")
    try:
        sent = api.send_message(chat_id, text, reply_to=reply_to)
        mid = sent["message_id"]
    except TGError:
        return

    for stage_idx, stage in enumerate([events.STAGE2, events.STAGE3, events.STAGE4], start=2):
        _sleep(config.BATTLE_TICK)
        ev = events.render(random.choice(stage), name_a, name_b)
        txt = (f"⚔️ نبرد تکیدویی در جریان است!\n\n{head}\n\n━━━━━━━━━━━━━\n"
               f"🥋 {ev}\n\n⏱ مرحله {fa(stage_idx)} از 4")
        try:
            api.edit_message(chat_id, mid, txt)
        except TGError:
            return  # پیام حذف شده؛ نبرد متوقف می‌شود

    _sleep(config.BATTLE_TICK)

    # ---- اعلام نتیجه و جوایز (قدرت آیتم‌ها روی شانس پیروزی اثر دارد) ----
    power_a = 1 + boost_a / 100
    power_b = 1 + boost_b / 100
    a_wins = random.random() < power_a / (power_a + power_b)
    winner_id, winner_name, loser_id, loser_name = (
        (uid, name_a, tid, name_b) if a_wins else (tid, name_b, uid, name_a))
    win_line = events.render(random.choice(events.WIN_LINES), winner_name, loser_name)
    lose_line = events.render(random.choice(events.LOSE_LINES), winner_name, loser_name)

    t = random.randint(config.BATTLE_TAKIDO_MIN, config.BATTLE_TAKIDO_MAX)
    p = random.randint(config.BATTLE_POINTS_MIN, config.BATTLE_POINTS_MAX)
    db.ensure_user(winner_id, winner_name)
    db.ensure_user(loser_id, loser_name)
    wu = db.get_user(winner_id)
    before_level = level_for_points(wu["points"]) if wu else 1
    db.add_takido(winner_id, t)
    _, after_level = db.add_points(winner_id, p)
    db.add_win(winner_id)
    db.add_loss(loser_id)
    db.inc_meta("total_battles")

    lvl_line = ""
    if after_level > before_level:
        lvl_line = f"\n\n🎖 ترفیع سطح! {winner_name} به سطح {fa(after_level)} رسید!"

    final = (f"🏁 نبرد تکیدویی به پایان رسید!\n\n{head}\n\n━━━━━━━━━━━━━\n"
             f"{win_line}\n{lose_line}\n\n"
             f"🎁 جوایز پیروزی: {fa(t)} تکیدو 💰 و {fa(p)} امتیاز ⭐ به {winner_name}\n"
             f"📉 {loser_name} این بار چیزی نگرفت!"
             f"{lvl_line}")
    try:
        api.edit_message(chat_id, mid, final)
    except TGError:
        api.send_message(chat_id, final)


def _sleep(seconds: float):
    time.sleep(seconds)
