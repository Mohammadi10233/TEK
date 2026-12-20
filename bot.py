# -*- coding: utf-8 -*-
"""بات نیما تکیدو 🗽 — نقطه ورود اصلی.

اجرا در GitHub Actions:
- بار فرد (run_number فرد): بعد از ۵:۵۸ ساعت ران جدید dispatch و خارج می‌شود
- بار زوج: بعد از ۵:۵۹ ساعت (۶ ساعت دقیقه = حد سخت گیت‌هاب؛ نزدیک‌ترین مقدار امن)
- واچ‌داگ جداگانه هم اگر رانی در جریان نبود، ران جدید می‌سازد (شبکه ایمنی)
"""
import os
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone

import admin
import cloud
import config
import db
import handlers
import shop
from tg import TelegramAPI, fa, now_tz


def log(msg: str):
    print(f"[{now_tz().strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------- زمان‌بند: بکاپ روزانه ساعت ۱۲ + ذخیره ابری دوره‌ای ----------
def scheduler_thread(api: TelegramAPI):
    next_daily = _next_noon()
    last_save = 0.0
    while True:
        now = time.time()
        if now >= next_daily:
            try:
                admin.send_database(api, config.ADMIN_ID)
                log("بکاپ روزانه ساعت ۱۲ برای ادمین کل ارسال شد ✅")
            except Exception:
                traceback.print_exc()
            next_daily = _next_noon()
            log(f"بکاپ روزانه بعدی: {datetime.fromtimestamp(next_daily, now_tz().tzinfo)}")
        if cloud.available() and now - last_save >= config.CLOUD_SAVE_EVERY:
            try:
                cloud.save()
            except Exception:
                traceback.print_exc()
            last_save = now
        # جعبه‌های آماده باز شدن
        try:
            opened = shop.open_due_boxes(api)
            if opened:
                log(f"{opened} جعبه باز شد و نتیجه برای صاحبانش ارسال شد 📦")
        except Exception:
            traceback.print_exc()
        time.sleep(config.BOX_CHECK_EVERY)


def _next_noon() -> float:
    tz = now_tz().tzinfo
    today = datetime.now(tz)
    candidate = today.replace(hour=config.DAILY_BACKUP_HOUR, minute=0, second=0, microsecond=0)
    if candidate <= today:
        candidate += timedelta(days=1)
    return candidate.timestamp()


# ---------- تایمر ری‌استارت خودکار (فرد ۵:۵۸ / زوج ۵:۵۹) ----------
def restart_thread():
    if config.RUN_NUMBER % 2 == 1:
        wait = config.RESTART_ODD_SLEEP
        log(f"بار فرد (#{config.RUN_NUMBER}) → ری‌استارت بعد از ۵:۵۸ ساعت")
    else:
        wait = config.RESTART_EVEN_SLEEP
        log(f"بار زوج (#{config.RUN_NUMBER}) → ری‌استارت بعد از ۵:۵۹ ساعت (حد سخت گیت‌هاب: ۶ ساعت)")
    time.sleep(wait)
    log("زمان ری‌استارت رسید؛ ذخیره دیتابیس و dispatch ران جدید...")
    try:
        cloud.save()
    except Exception:
        traceback.print_exc()
    # dispatch با تلاش مجدد؛ اگر تا حد گیت‌هاب نشد، واچ‌داگ خودش ران جدید می‌سازد
    deadline = time.time() + 120
    while time.time() < deadline:
        if cloud.dispatch_restart():
            log("خروج تمیز برای شروع ران جدید. 🗽")
            os._exit(0)
        time.sleep(20)
    log("dispatch بالاخره نشد؛ واچ‌داگ ران جدید را می‌سازد. خروج...")
    os._exit(0)


# ---------- حلقه polling ----------
def polling_loop(api: TelegramAPI):
    offset = 0
    conflict_since = None
    while True:
        try:
            updates = api.get_updates(offset, timeout=35)
            if conflict_since is not None:
                log("✅ تداخل polling رفع شد؛ ادامه کار عادی.")
            conflict_since = None
            for upd in updates:
                offset = upd["update_id"] + 1
                handlers.handle_update(api, upd)
        except Exception as e:
            code = getattr(e, "code", None)
            if code == 409:  # ران دیگری روی همین توکن polling می‌کند
                if conflict_since is None:
                    conflict_since = time.time()
                    log("⚠️ تداخل polling (409)؛ منتظر آزاد شدن توکن...")
                if time.time() - conflict_since > 600:
                    log("تداخل بیش از ۱۰ دقیقه؛ خارج می‌شوم تا واچ‌داگ ران تازه بسازد.")
                    os._exit(0)
                time.sleep(20)
            else:
                traceback.print_exc()
                time.sleep(5)


# ---------- main ----------
def main():
    print("🗽 نیما تکیدو — راه‌اندازی...", flush=True)
    if not config.BOT_TOKEN:
        print("خطا: BOT_TOKEN تنظیم نشده!", flush=True)
        sys.exit(1)

    # ترتیب حیاتی (باگ v1.1.0): اول بازیابی دیتابیس ابری، بعد ساخت جداول/مایگریشن.
    # اگر اول init شود و بعد restore فایل دیتابیس را با بکاپ قدیمی بازنویسی کند،
    # جداول جدید (boxes/items) و اسکیمای تازه states از بین می‌روند و همه پیام‌ها
    # با «no such column: key» بی‌صدا کرش می‌کنند و بات به هیچ‌چیز جواب نمی‌دهد!
    if cloud.available():
        try:
            if cloud.restore():
                log("دیتابیس ابری بازیابی شد؛ مایگریشن روی دیتای واقعی انجام می‌شود...")
        except Exception:
            traceback.print_exc()
    else:
        log("cloud غیرفعال (GH_PAT/GH_REPO/DB_KEY ناقص)؛ فقط دیتابیس محلی.")

    db.init(config.DB_PATH)
    log(f"دیتابیس آماده و مایگریت شد: {config.DB_PATH}")

    api = TelegramAPI(config.BOT_TOKEN)
    api.init()  # getMe + deleteWebhook(drop_pending_updates=True)
    log(f"✅ بات آنلاین شد: @{api.bot_username} (بار #{config.RUN_NUMBER})")

    threading.Thread(target=scheduler_thread, args=(api,), daemon=True).start()
    threading.Thread(target=restart_thread, daemon=True).start()
    log("پولینگ شروع شد...")
    polling_loop(api)


if __name__ == "__main__":
    main()
