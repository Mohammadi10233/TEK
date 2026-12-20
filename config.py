# -*- coding: utf-8 -*-
"""تنظیمات مرکزی بات نیما تکیدو — همه مقادیر حساس از متغیرهای محیطی خوانده می‌شوند."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("TEK_DATA_DIR") or os.path.join(os.path.dirname(BASE_DIR), "data")
DB_PATH = os.path.join(DATA_DIR, "taekwondo.db")

# ---- توکن‌ها (فقط از محیط؛ هیچ‌وقت در کد نوشته نمی‌شوند) ----
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
GH_PAT = os.environ.get("GH_PAT", "").strip()
GH_REPO = os.environ.get("GH_REPO", "").strip()  # مثل: Mohammadi10233/TEK
DB_KEY = os.environ.get("DB_KEY", "").strip()

# ---- ادمین کل ----
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8221980557"))

# ---- شماره ران (برای چرخه‌ی زوج/فرد ری‌استارت) ----
RUN_NUMBER = int(os.environ.get("RUN_NUMBER", "1") or "1")

# ---- چرخه ری‌استارت خودکار (ثانیه) ----
# بار فرد: 5:58:00  => 21480 ثانیه
# بار زوج: 5:59:00  => 21540 ثانیه (۶ ساعت دقیقه = محدودیت سخت گیت‌هاب است و
#            باعث کِش شدن ران بدون ران جدید می‌شود؛ ۵:۵۹ نزدیک‌ترین مقدار امن است)
RESTART_ODD_SLEEP = int(os.environ.get("RESTART_ODD_SLEEP", "21480"))
RESTART_EVEN_SLEEP = int(os.environ.get("RESTART_EVEN_SLEEP", "21540"))

# ---- بکاپ ابری دیتابیس ----
CLOUD_SAVE_EVERY = int(os.environ.get("CLOUD_SAVE_EVERY", "1800"))  # هر ۳۰ دقیقه
DB_BACKUP_PATH_IN_REPO = "data/backup.bin"

# ---- ساعت ارسال دیتابیس روزانه برای ادمین کل (به وقت تهران) ----
TZ_NAME = "Asia/Tehran"
DAILY_BACKUP_HOUR = int(os.environ.get("DAILY_BACKUP_HOUR", "12"))

# ---- بازی ----
EARN_COOLDOWN = 5 * 60          # کول‌داون «نیما تکیدو»: ۵ دقیقه
EARN_TAKIDO_MIN, EARN_TAKIDO_MAX = 3, 7
EARN_POINTS_MIN, EARN_POINTS_MAX = 1, 3

BATTLE_COOLDOWN = 10 * 60       # کول‌داون «نبرد تکیدویی»: ۱۰ دقیقه
BATTLE_TICK = float(os.environ.get("BATTLE_TICK", "15"))   # هر ۱۵ ثانیه یک اتفاق
BATTLE_TAKIDO_MIN, BATTLE_TAKIDO_MAX = 4, 9
BATTLE_POINTS_MIN, BATTLE_POINTS_MAX = 2, 4

# ---- گزارش (ریپلای) ----
REPORT_MAX_CHARS = 750

# ---- چیستان ----
RIDDLE_TIME = float(os.environ.get("RIDDLE_TIME", "60"))   # مهلت جواب (ثانیه)
RIDDLE_COOLDOWN = 30 * 60       # کول‌داون چیستان: ۳۰ دقیقه
RIDDLE_TAKIDO_MIN, RIDDLE_TAKIDO_MAX = 6, 12
RIDDLE_POINTS_MIN, RIDDLE_POINTS_MAX = 3, 7

# ---- جایزه روزانه ----
DAILY_COOLDOWN = 24 * 60 * 60
DAILY_TAKIDO_MIN, DAILY_TAKIDO_MAX = 3, 20
DAILY_POINTS_MIN, DAILY_POINTS_MAX = 0, 7

# ---- ماچ و فروشگاه ----
KISS_COOLDOWN = 60
KISS_MIN_LEVEL = 2
SHOP_MIN_LEVEL = 2
BOX_CHECK_EVERY = 30            # هر ۳۰ ثانیه چک جعبه‌های آماده باز شدن
