# -*- coding: utf-8 -*-
"""کلاینت تلگرام (خام، بر پایه requests) + ابزارهای نمایش فارسی.

دکمه‌ها از فیلد رسمی Bot API 9.4+ یعنی style پشتیبانی می‌کنند:
  "danger" (قرمز) | "success" (سبز) | "primary" (آبی)
"""
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(value) -> str:
    """عدد به شکل انگلیسی و بدون جداکننده — قابل کپی مستقیم."""
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return str(value)


def btn(text: str, callback: str = None, url: str = None, style: str = None) -> dict:
    """ساخت یک دکمه inline با رنگ اختیاری (style)."""
    d = {"text": text}
    if url is not None:
        d["url"] = url
    elif callback is not None:
        d["callback_data"] = callback
    if style in ("danger", "success", "primary"):
        d["style"] = style
    return d


class TGError(Exception):
    def __init__(self, error_code, description):
        super().__init__(f"[{error_code}] {description}")
        self.code = error_code
        self.description = description


class TelegramAPI:
    def __init__(self, token: str):
        self.token = token
        self.base = f"https://api.telegram.org/bot{token}"
        self.session = requests.Session()
        self.bot_id = None
        self.bot_username = ""
        self.bot_name = ""

    def call(self, method: str, **params):
        r = self.session.post(f"{self.base}/{method}", json=params, timeout=70)
        data = r.json()
        if not data.get("ok"):
            raise TGError(data.get("error_code", 0), data.get("description", "?"))
        return data["result"]

    def call_multipart(self, method: str, file_field: str, file_bytes: bytes,
                       filename: str, **params):
        files = {file_field: (filename, file_bytes)}
        r = self.session.post(f"{self.base}/{method}", data=params, files=files, timeout=120)
        data = r.json()
        if not data.get("ok"):
            raise TGError(data.get("error_code", 0), data.get("description", "?"))
        return data["result"]

    # ---- اطلاعات بات ----
    def get_me(self):
        me = self.call("getMe")
        self.bot_id = me["id"]
        self.bot_username = me.get("username", "")
        self.bot_name = me.get("first_name", "")
        return me

    def init(self):
        """getMe + حذف وب‌هوک قدیمی + خاموش کردن خودکار Privacy Mode."""
        self.get_me()
        self.call("deleteWebhook", drop_pending_updates=True)
        try:
            # can_read_all_group_messages=True یعنی Privacy Mode خاموش می‌شود؛
            # بات بدون ادمین بودن هم همه دستورات گروه را می‌بیند.
            self.call("setMySettings", can_read_all_group_messages=True)
        except TGError as e:
            print(f"[init] تنظیم خودکار Privacy ناموفق بود: {e}")

    # ---- دریافت آپدیت‌ها ----
    def get_updates(self, offset: int, timeout: int = 35):
        return self.call("getUpdates", offset=offset, timeout=timeout,
                         allowed_updates=["message", "callback_query", "my_chat_member"])

    # ---- ارسال پیام ----
    def send_message(self, chat_id, text, keyboard=None, reply_to=None, parse_mode=None):
        params = {"chat_id": chat_id, "text": text[:4096]}
        if keyboard:
            params["reply_markup"] = {"inline_keyboard": keyboard}
        if reply_to:
            params["reply_to_message_id"] = reply_to
        if parse_mode:
            params["parse_mode"] = parse_mode
        return self.call("sendMessage", **params)

    def edit_message(self, chat_id, message_id, text, keyboard=None):
        params = {"chat_id": chat_id, "message_id": message_id, "text": text[:4096]}
        if keyboard:
            params["reply_markup"] = {"inline_keyboard": keyboard}
        return self.call("editMessageText", **params)

    def send_photo(self, chat_id, photo_bytes: bytes, caption: str = "",
                   filename: str = "profile.jpg", reply_to=None):
        params = {"chat_id": chat_id, "caption": caption[:1024]}
        if reply_to:
            params["reply_to_message_id"] = reply_to
        return self.call_multipart("sendPhoto", "photo", photo_bytes, filename, **params)

    def send_document(self, chat_id, file_bytes: bytes, filename: str, caption: str = ""):
        return self.call_multipart("sendDocument", "document", file_bytes, filename,
                                   chat_id=chat_id, caption=caption[:1024])

    def answer_callback(self, callback_id: str, text: str = "", alert: bool = False):
        try:
            self.call("answerCallbackQuery", callback_query_id=callback_id,
                      text=text[:200], show_alert=alert)
        except TGError:
            pass  # دیر جواب دادن باعث خطای کوچک می‌شود؛ مهم نیست

    # ---- عکس پروفایل ----
    _photo_cache = {}

    def get_profile_photo(self, user_id: int):
        """بایت‌های عکس پروفایل کاربر یا None. کش ۱۰ دقیقه‌ای."""
        cached = self._photo_cache.get(user_id)
        if cached and time.time() - cached[0] < 600:
            return cached[1]
        try:
            res = self.call("getUserProfilePhotos", user_id=user_id, limit=1)
            if not res.get("total_count"):
                return None
            sizes = res["photos"][0]
            file_id = sizes[-1]["file_id"]  # بزرگ‌ترین سایز
            f = self.call("getFile", file_id=file_id)
            url = f"https://api.telegram.org/file/bot{self.token}/{f['file_path']}"
            r = self.session.get(url, timeout=60)
            if r.status_code == 200:
                data = r.content
                self._photo_cache[user_id] = (time.time(), data)
                return data
        except TGError:
            pass
        return None


# ---------- ابزارهای زمان/تاریخ (به وقت تهران) ----------

def now_tz() -> datetime:
    return datetime.now(ZoneInfo("Asia/Tehran"))


def today_str() -> str:
    return now_tz().strftime("%Y-%m-%d")


def fa_date(ts: float = None) -> str:
    if ts is None:
        ts = time.time()
    dt = datetime.fromtimestamp(float(ts), ZoneInfo("Asia/Tehran"))
    return (f"{fa(dt.year)}/{fa(dt.month)}/{fa(dt.day)} "
            f"- {fa('%02d' % dt.hour)}:{fa('%02d' % dt.minute)}")


def fmt_duration(seconds) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    parts = []
    if h:
        parts.append(f"{fa(h)} ساعت")
    if m:
        parts.append(f"{fa(m)} دقیقه")
    if sec:
        parts.append(f"{fa(sec)} ثانیه")
    return " و ".join(parts) if parts else "0 ثانیه"
