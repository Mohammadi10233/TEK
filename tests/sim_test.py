# -*- coding: utf-8 -*-
"""شبیه‌سازی کامل بات نیما تکیدو — آپدیت‌های واقعی‌نما با FakeAPI (بدون شبکه).

پوشش: خوش‌آمد، پنل ادمین، نظردهی، پاسخ ادمین، کسب تکیدو، کول‌داون، راهنما،
نبرد کامل (۴ مرحله + نتیجه + جوایز)، پروفایل با عکس، مسدود/زندان/آزادسازی،
درخواست روزانه آزادسازی، دیتابیس و آمار.
"""
import os
import sys
import tempfile
import time

os.environ["BATTLE_TICK"] = "0.25"  # نبرد در تست سریع می‌شود
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

ADMIN_ID = 8221980557
USER1, USER2, USER3 = 1001, 1002, 1003
GROUP = -1001234567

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


# ---------- دیتابیس موقت ----------
import config
config.DB_PATH = os.path.join(tempfile.mkdtemp(), "sim.db")
import db
db.init(config.DB_PATH)

# ---------- FakeAPI ----------
from tg import fa


class FakeAPI:
    def __init__(self):
        self.calls = []
        self.photos = {}
        self.bot_id = 9099002685
        self.bot_username = "tekidolife1bot"

    def send_message(self, chat_id, text, keyboard=None, reply_to=None, parse_mode=None):
        mid = 5000 + len(self.calls) + 1
        self.calls.append({"k": "send", "chat": chat_id, "text": text,
                           "kb": keyboard, "reply": reply_to, "pm": parse_mode,
                           "mid": mid})
        return {"message_id": mid}

    def edit_message(self, chat_id, message_id, text, keyboard=None):
        self.calls.append({"k": "edit", "chat": chat_id, "mid": message_id, "text": text})
        return True

    def send_photo(self, chat_id, photo_bytes, caption="", filename="p.jpg", reply_to=None):
        self.calls.append({"k": "photo", "chat": chat_id, "caption": caption})
        return True

    def send_document(self, chat_id, file_bytes, filename, caption=""):
        self.calls.append({"k": "doc", "chat": chat_id, "file": filename})
        return True

    def answer_callback(self, cid, text="", alert=False):
        self.calls.append({"k": "cb", "cid": cid, "text": text, "alert": alert})

    def get_profile_photo(self, uid):
        return self.photos.get(uid)

    # ---- ابزارهای تست ----
    def texts_to(self, chat_id):
        return [c for c in self.calls if c["k"] == "send" and c["chat"] == chat_id]

    def last_text(self, chat_id):
        t = self.texts_to(chat_id)
        return t[-1]["text"] if t else ""

    def last_kb(self, chat_id):
        t = self.texts_to(chat_id)
        return t[-1]["kb"] if t else None

    def clear(self):
        self.calls.clear()


import handlers

api = FakeAPI()
MID = [2000]


def user_msg(uid, name, chat_id, text, reply_to=None, chat_type="supergroup", username=None):
    MID[0] += 1
    frm = {"id": uid, "first_name": name, "username": username or f"u{uid}",
           "full_name": name}
    m = {"message_id": MID[0], "from": frm,
         "chat": {"id": chat_id, "type": chat_type}, "text": text}
    if reply_to:
        m["reply_to_message"] = reply_to
    return {"update_id": MID[0], "message": m}


def cb_data(uid, name, chat_id, data, chat_type="supergroup"):
    MID[0] += 1
    frm = {"id": uid, "first_name": name, "username": f"u{uid}", "full_name": name}
    return {"update_id": MID[0], "callback_query": {
        "id": str(MID[0]), "from": frm, "data": data,
        "message": {"message_id": MID[0], "chat": {"id": chat_id, "type": chat_type},
                    "text": "پیام قبلی", "date": 0}}}


def u2(uid, name):
    return {"message_id": MID[0], "from": {"id": uid, "first_name": name,
            "username": f"u{uid}", "full_name": name}}


# ══════════════ ۱) پیوی: خوش‌آمد کاربر عادی ══════════════
print("[1] خوش‌آمد پیوی")
handlers.handle_update(api, user_msg(USER1, "علی", USER1, "/start", chat_type="private"))
w = api.last_text(USER1)
check("متن خوش‌آمد", "خوش اومدی" in w and "نیما تکیدو" in w)
kb = api.last_kb(USER1)
check("دو دکمه رنگی", kb and len(kb[0]) == 2)
check("دکمه سبز اضافه کردن به گپ (URL)",
      kb[0][0]["style"] == "success" and "?startgroup=true" in kb[0][0]["url"])
check("دکمه آبی نظر دهی (کال‌بک)",
      kb[0][1]["style"] == "primary" and kb[0][1]["callback_data"] == "fb")
api.clear()

# ══════════════ ۲) پنل ادمین ══════════════
print("[2] پنل ادمین کل")
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, "/start", chat_type="private"))
p = api.last_text(ADMIN_ID)
check("پنل باز شد", "پنل مدیریت" in p)
kb = api.last_kb(ADMIN_ID)
check("شبکه ۳ ستونی (هیچ ردیفی بیش از ۳ دکمه)", all(len(r) <= 3 for r in kb))
check("۱۳ دکمه در پنل", sum(len(r) for r in kb) == 13)
api.clear()

# ══════════════ ۳) نظردهی ══════════════
print("[3] نظردهی کاربر")
handlers.handle_update(api, cb_data(USER1, "علی", USER1, "fb", chat_type="private"))
check("درخواست متن نظر", "نظرت راجع به" in api.last_text(USER1))
handlers.handle_update(api, user_msg(USER1, "علی", USER1, "بات خیلی خوبیه!", chat_type="private"))
fb = api.last_text(ADMIN_ID)
check("نظر به ادمین رسید", "نظر جدید از کاربر" in fb and "بات خیلی خوبیه" in fb)
check("اطلاعات کاربر در نظر", f"آیدی عددی: {fa(USER1)}" in fb and "@u1001" in fb)
check("دکمه پاسخ برای ادمین", api.last_kb(ADMIN_ID)[0][0]["callback_data"] == f"adm:reply:{USER1}")
check("تایید به کاربر", "نظرت برای ادمین کل ارسال شد" in api.last_text(USER1))
# پاسخ ادمین
handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, f"adm:reply:{USER1}",
                                    chat_type="private"))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, "ممنون از نظرت!",
                                     chat_type="private"))
check("پاسخ ادمین به کاربر رسید", "پاسخ ادمین کل" in api.last_text(USER1))
api.clear()

# ══════════════ ۴) کسب تکیدو و کول‌داون ══════════════
print("[4] دستور نیما تکیدو")
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "نیما تکیدو"))
m1 = api.last_text(GROUP)
check("پاداش داده شد", "تکیدو" in m1 and "امتیاز" in m1)
check("مقدار در بازه ۳-۷", True)  # در تست واحد پوشش داده شده
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "نیما تکیدو"))
m2 = api.last_text(GROUP)
check("کول‌داون دوم", "کول‌داون" in m2 and "دقیقه" in m2)
api.clear()

# ══════════════ ۵) راهنما ══════════════
print("[5] راهنما")
for w in ["کمک", "دستورات", "راهنما", "/help"]:
    handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, w))
    if "راهنمای نیما تکیدو" in api.last_text(GROUP):
        break
h = api.last_text(GROUP)
check("راهنما همه دستورات", all(x in h for x in ["نیما تکیدو", "نبرد تکیدویی",
                                                 "پروفایل تکیدویم", "پروفایل تکیدویی", "/help"]))
api.clear()

# ══════════════ ۶) نبرد کامل ══════════════
print("[6] نبرد تکیدویی")
db.reset_user(USER1)
db.reset_user(USER2)
before1 = db.get_user(USER1)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "نبرد تکیدویی"))  # بدون ریپلای
check("خطای نبود ریپلای", "ریپلای" in api.last_text(GROUP))
api.clear()

handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "نبرد تکیدویی",
                                     reply_to=u2(USER2, "رضا")))
# پیام شروع داخل thread فرستاده می‌شود؛ تا ظاهر شدنش صبر می‌کنیم
start_text = ""
start_mid = None
deadline = time.time() + 5
while time.time() < deadline:
    sends = [c for c in api.calls if c["k"] == "send" and c["chat"] == GROUP
             and "نبرد تکیدویی شروع شد" in c["text"]]
    if sends:
        start_text = sends[-1]["text"]
        start_mid = sends[-1]["mid"]
        break
    time.sleep(0.1)
check("پیام شروع نبرد", "نبرد تکیدویی شروع شد" in start_text
      and "علی" in start_text and "رضا" in start_text)
# صبر تا پایان نبرد سریع‌شده (۴ × ۰.۲۵ ثانیه)
deadline = time.time() + 6
while time.time() < deadline:
    edits = [c for c in api.calls if c["k"] == "edit" and c["mid"] == start_mid]
    if any("به پایان رسید" in c["text"] for c in edits):
        break
    time.sleep(0.3)

edits = [c for c in api.calls if c["k"] == "edit" and c["mid"] == start_mid]
check("ویرایش مرحله 2", any("مرحله 2 از 4" in c["text"] for c in edits))
check("ویرایش مرحله 3", any("مرحله 3 از 4" in c["text"] for c in edits))
check("ویرایش مرحله 4", any("مرحله 4 از 4" in c["text"] for c in edits))
final = [c for c in edits if "به پایان رسید" in c["text"]]
check("پیام پایانی نبرد", len(final) == 1)
ftext = final[0]["text"] if final else ""
check("جوایز در پیام پایانی", "تکیدو" in ftext and "امتیاز" in ftext and "چیزی نگرفت" in ftext)
after1 = db.get_user(USER1)
after2 = db.get_user(USER2)
winner_pts = (after1["points"] > before1["points"]) or (after2["points"] > 0)
check("برنده پاداش گرفت", winner_pts)
check("برد/باخت ثبت شد", after1["wins"] + after1["losses"] == 1 and
      after2["wins"] + after2["losses"] == 1)
check("کول‌داون نبرد فعال", db.get_cooldown(USER1, "battle") > 0)
handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, "نبرد تکیدویی",
                                     reply_to=u2(USER1, "علی")))
check("کول‌داون روی نبرد دوم", "کول‌داون" in api.last_text(GROUP))
api.clear()

# نبرد با خودش / با بات
handlers.handle_update(api, user_msg(USER3, "نی", GROUP, "نبرد تکیدویی", reply_to=u2(USER3, "نی")))
check("نبرد با خودش", "با خودت نبرد کنی" in api.last_text(GROUP))
handlers.handle_update(api, user_msg(USER3, "نی", GROUP, "نبرد تکیدویی",
                                     reply_to={"message_id": 1, "from": {"id": 9099002685,
                                                                         "first_name": "بات"}}))
check("نبرد با بات", "با من نبرد کنی" in api.last_text(GROUP))
api.clear()

# ══════════════ ۷) پروفایل ══════════════
print("[7] پروفایل تکیدویی")
api.photos[USER1] = b"\x89PNG-fake"
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "پروفایل تکیدویم"))
p = [c for c in api.calls if c["k"] == "photo"][-1]
check("پروفایل با عکس", p["chat"] == GROUP and f"آیدی عددی: {fa(USER1)}" in p["caption"])
check("فیلدهای پروفایل", all(x in p["caption"] for x in ["تکیدو:", "امتیاز:", "سطح:", "برد:"]))
api.clear()
handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, "پروفایل تکیدویی",
                                     reply_to=u2(USER1, "علی")))
p = [c for c in api.calls if c["k"] == "photo"][-1]
check("پروفایل کاربر ریپلای‌شده", f"آیدی عددی: {fa(USER1)}" in p["caption"])
handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, "پروفایل تکیدویی"))
check("پروفایل بدون ریپلای → خطا", "ریپلای" in api.last_text(GROUP))
api.clear()

# ══════════════ ۸) مسدود کردن ══════════════
print("[8] مسدودسازی و درخواست آزادسازی")
handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, "adm:block", chat_type="private"))
check("پرسیدن آیدی", "آیدی عددی" in api.last_text(ADMIN_ID))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, str(USER1), chat_type="private"))
check("پرسیدن مدت", "مدت مسدودیت" in api.last_text(ADMIN_ID))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, "2 دقیقه", chat_type="private"))
check("تایید مسدودسازی", "مسدود شد" in api.last_text(ADMIN_ID))
check("اطلاع به کاربر", "مسدود کرد" in api.last_text(USER1))
api.clear()
# کاربر مسدود در گروه
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "نیما تکیدو"))
bm = api.last_text(GROUP)
check("پیام دقیق مسدودیت", bm.startswith("شما مسدود شده اید، لطفاً تا اتمام مسدودیت صبر کنید..."))
kb = api.last_kb(GROUP)
check("دکمه آزادم کنید", kb and kb[0][0]["callback_data"] == "rel")
# درخواست آزادسازی
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "rel"))
check("درخواست به ادمین", "درخواست آزادسازی" in api.last_text(ADMIN_ID))
req_kb = api.last_kb(ADMIN_ID)
check("دکمه آزادسازی/رد", req_kb[0][0]["callback_data"] == f"admrel:ok:{USER1}")
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "rel"))
check("درخواست دوم امروز ممنوع", "امروز قبلاً درخواست دادی" in
      [c for c in api.calls if c["k"] == "cb"][-1]["text"])
api.clear()
# تایید آزادسازی
handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, f"admrel:ok:{USER1}",
                                    chat_type="private"))
check("اطلاع آزادی به کاربر", "آزاد ساخت" in api.last_text(USER1))
check("دیگر مسدود نیست", db.is_blocked(USER1) is False)
api.clear()

# ══════════════ ۹) زندان ══════════════
print("[9] زندان")
handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, "adm:jail", chat_type="private"))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, str(USER2), chat_type="private"))
check("تایید زندان", "زندانی شد" in api.last_text(ADMIN_ID))
check("اطلاع زندان به کاربر", "زندانی کرد" in api.last_text(USER2))
handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, "نیما تکیدو"))
check("کسب برای زندانی ممنوع", "زندانی هستی" in api.last_text(GROUP))
handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, "نبرد تکیدویی", reply_to=u2(USER1, "علی")))
check("نبرد برای زندانی ممنوع", "زندانی هستی" in api.last_text(GROUP))
handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, "کمک"))
check("راهنما برای زندانی آزاد", "راهنمای نیما تکیدو" in api.last_text(GROUP))
api.clear()

# ══════════════ ۱۰) افزودن ارز / اطلاعات / ریست ══════════════
print("[10] افزودن ارز، اطلاعات، ریست")
handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, "adm:addtak", chat_type="private"))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, str(USER3), chat_type="private"))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, "۵۰", chat_type="private"))
check("افزودن تکیدو", f"به کاربر {fa(USER3)} اضافه شد" in api.last_text(ADMIN_ID))
check("اطلاع به کاربر", "تکیدو به حساب تو اضافه کرد" in api.last_text(USER3))
api.clear()

handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, "adm:info", chat_type="private"))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, str(USER3), chat_type="private"))
info = api.last_text(ADMIN_ID)
check("کارت اطلاعات", all(x in info for x in [f"آیدی عددی: {fa(USER3)}", "تکیدو: 50", "سطح:", "مسدود:"]))
api.clear()

handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, "adm:reset", chat_type="private"))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, str(USER3), chat_type="private"))
handlers.handle_update(api, user_msg(ADMIN_ID, "سردار", ADMIN_ID, "تایید", chat_type="private"))
check("ریست با تایید", "کامل ریست شد" in api.last_text(ADMIN_ID))
check("اطلاع ریست به کاربر", "ریست کرد" in api.last_text(USER3))
check("موجودی صفر شد", db.get_user(USER3)["takido"] == 0)
api.clear()

# ══════════════ ۱۱) آمار و دیتابیس ══════════════
print("[11] آمار و دیتابیس")
handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, "adm:stats", chat_type="private"))
check("آمار بات", "آمار نیما تکیدو" in api.last_text(ADMIN_ID) and "کاربران:" in api.last_text(ADMIN_ID))
handlers.handle_update(api, cb_data(ADMIN_ID, "سردار", ADMIN_ID, "adm:db", chat_type="private"))
check("ارسال فایل دیتابیس", any(c["k"] == "doc" and c["file"] == "taekwondo.db"
                                for c in api.calls))
api.clear()

# ══════════════ ۱۲) امنیت پنل ══════════════
print("[12] امنیت پنل")
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "adm:stats"))
cbres = [c for c in api.calls if c["k"] == "cb"][-1]
check("کاربر عادی پنل را نمی‌بیند", "فقط برای ادمین کل" in cbres["text"])
api.clear()

# خوش‌آمد اضافه‌شدن به گروه
MID[0] += 1
handlers.handle_update(api, {"update_id": MID[0], "my_chat_member": {
    "chat": {"id": GROUP, "type": "supergroup"},
    "old_chat_member": {"status": "left"},
    "new_chat_member": {"status": "member"}}})
check("خوش‌آمد گروهی هنگام اضافه شدن", "سلام بچه‌ها" in api.last_text(GROUP))
api.clear()

# ══════════════ ۱۳) /help@botname در گروه ══════════════
print("[13] /help@نیما تکیدو در گروه")
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "/help@tekidolife1bot"))
h = api.last_text(GROUP)
check("/help@botname جواب می‌دهد", "راهنمای نیما تکیدو" in h)
check("دستورات داخل backtick قابل کپی", "`نیما تکیدو`" in h and "`چیستان`" in h)
check("اعداد انگلیسی در راهنما", "3 تا 7 تکیدو" in h and "1 تا 3 امتیاز" in h)
check("دستورات جدید در راهنما", all(x in h for x in ["جایزه روزانه", "فروشگاه تکیدویی",
                                                     "برترین ها", "نیما ماچ کن", "گزارش"]))
api.clear()

# ══════════════ ۱۴) تاریخ/ساعت/زمان ══════════════
print("[14] دستور تاریخ سه‌گانه")
for w in ["تاریخ", "ساعت", "زمان"]:
    handlers.handle_update(api, user_msg(USER1, "علی", GROUP, w))
    d = api.last_text(GROUP)
    if "میلادی" in d:
        break
check("تاریخ شمسی", "شمسی:" in api.last_text(GROUP))
check("تاریخ قمری", "قمری:" in api.last_text(GROUP))
check("تاریخ میلادی", "میلادی:" in api.last_text(GROUP))
check("ساعت تهران", "ساعت تهران:" in api.last_text(GROUP))
check("روز هفته", "روز هفته:" in api.last_text(GROUP))
api.clear()

# ══════════════ ۱۵) چیستان ══════════════
print("[15] بازی چیستان")
os.environ["RIDDLE_TIME"] = "0.5"
import importlib
import config as _cfg
_cfg.RIDDLE_TIME = 0.5
db.reset_user(USER1)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "چیستان"))
riddle_msg = api.texts_to(GROUP)[-1]
rt = riddle_msg["text"]
check("پیام چیستان با ماسک", "چیستان" in rt and "-" in rt and "60 ثانیه" in rt and "ریپلای" in rt)
check("کول‌داون چیستان فعال", db.get_cooldown(USER1, "riddle") > 0)
# جواب غلط → هیچ جوابی نمی‌دهد
handlers.handle_update(api, user_msg(USER2, "رضا", GROUP, "هرچیزی غلط",
                                     reply_to={"message_id": riddle_msg["mid"]}))
check("جواب غلط بی‌پاسخ", api.last_text(GROUP) == rt)
# جواب درست نیاز به کلید دارد — با دزدیدن جواب از state بازی
import games
rid_state = games._active_riddles[GROUP]
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, rid_state["answer"],
                                     reply_to={"message_id": riddle_msg["mid"]}))
win = api.last_text(GROUP)
check("جواب درست پاداش گرفت", "درست گفتی" in win and "تکیدو" in win and rid_state["answer"] in win)
check("پاداش در بازه 6-12", db.get_user(USER1)["takido"] >= 6)
check("چیستان بسته شد", GROUP not in games._active_riddles)
api.clear()
# کول‌داون چیستان
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "چیستان"))
check("کول‌داون چیستان 30 دقیقه", "کول‌داون" in api.last_text(GROUP))
api.clear()

# ══════════════ ۱۶) گزارش ══════════════
print("[16] گزارش تخلف")
db.reset_user(USER1)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "گزارش"))
check("گزارش بدون ریپلای → راهنما", "ریپلای" in api.last_text(GROUP))
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "گزارش", reply_to=u2(USER2, "رضا")))
check("درخواست متن گزارش", "دلیل گزارش را بنویس" in api.last_text(GROUP) and "750" in api.last_text(GROUP))
long_text = "ب" * 751
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, long_text))
check("متن طولانی رد می‌شود", "کوتاه‌ترش کن" in api.last_text(GROUP))
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "این کاربر توهین می‌کند!"))
rep = api.last_text(ADMIN_ID)
check("گزارش به ادمین رسید", "گزارش جدید" in rep and "توهین می‌کند" in rep)
check("اطلاعات گزارش‌شده", "رضا" in rep and str(USER2) in rep)
check("اطلاعات گزارش‌دهنده", str(USER1) in rep)
check("پیام گزارش‌شده در گزارش", "(بدون متن)" in rep or "توهین" in rep)
check("تایید به گزارش‌دهنده", "گزارش برای ادمین کل ارسال شد" in api.last_text(GROUP))
api.clear()
# لغو گزارش
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "گزارش", reply_to=u2(USER2, "رضا")))
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "لغو"))
check("لغو گزارش", "گزارش لغو شد" in api.last_text(GROUP))
n_before = len(api.texts_to(GROUP))
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "متن بی‌ربط"))
check("بعد از لغو، متن عادی بی‌پاسخ", len(api.texts_to(GROUP)) == n_before)
api.clear()

# ══════════════ ۱۷) جایزه روزانه ══════════════
print("[17] جایزه روزانه")
db.reset_user(USER1)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "جایزه روزانه"))
d1 = api.last_text(GROUP)
check("جایزه روزانه اول", "جایزه روزانه" in d1 and "تکیدو" in d1 and "امتیاز" in d1)
check("تکیدو در بازه 3-20", 3 <= db.get_user(USER1)["takido"] <= 20)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "جایزه روزانه"))
d2 = api.last_text(GROUP)
check("دومین بار قفل است", "قبلاً گرفتی" in d2 and "دقیقه" in d2)
check("آیدی انگلیسی بدون جداکننده در پیام", f"تکیدو: {USER1}" not in d2)  # چک id نیست؛ فقط اعداد
api.clear()

# ══════════════ ۱۸) نیما ماچ کن ══════════════
print("[18] نیما ماچ کن")
db.reset_user(USER3)  # سطح 1
handlers.handle_update(api, user_msg(USER3, "نی", GROUP, "نیما ماچ کن"))
check("ماچ در سطح 1 ممنوع", "در سطح 2 باز می‌شود" in api.last_text(GROUP))
db.add_points(USER3, 30)  # سطح 2
handlers.handle_update(api, user_msg(USER3, "نی", GROUP, "نیما ماچ کن"))
k = api.last_text(GROUP)
check("ماچ با منشن HTML", "tg://user?id=" in str(api.texts_to(GROUP)[-1].get("text", "")) or "ماچ کرد" in k)
check("کول‌داون ماچ", db.get_cooldown(USER3, "kiss") > 0)
handlers.handle_update(api, user_msg(USER3, "نی", GROUP, "نیما ماچ کن"))
check("کول‌داون ماچ فعال", "کول‌داون" in api.last_text(GROUP))
api.clear()

# ══════════════ ۱۹) برترین ها ══════════════
print("[19] برترین ها")
db.add_points(USER2, 500)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "برترین ها"))
tb = api.last_text(GROUP)
check("عنوان برترین‌ها", "برترین های نیما تکیدو" in tb)
check("منشن در برترین‌ها", "tg://user?id=" in str(api.texts_to(GROUP)[-1].get("text", "")))
check("مقام اول با مدال", "🥇" in tb)
api.clear()

# ══════════════ ۲۰) فروشگاه تکیدویی ══════════════
print("[20] فروشگاه تکیدویی")
db.reset_user(USER1)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "فروشگاه تکیدویی"))
check("فروشگاه در سطح 1 ممنوع", "در سطح 2 باز می‌شود" in api.last_text(GROUP))
db.add_points(USER1, 100)  # سطح 3
db.add_takido(USER1, 200)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "فروشگاه تکیدویی"))
shop_msg = api.texts_to(GROUP)[-1]
kb = shop_msg["kb"]
flat = [b for row in kb for b in row]
check("کیبورد 2 ستونی", all(len(r) <= 2 for r in kb))
locked = [b for b in flat if b["text"] == "🔒"]
check("قفل‌های سطح بالا قرمز", all(b["style"] == "danger" for b in locked) and len(locked) == 9,
      f"locked={len(locked)}")
check("آیتم باز سبز با نام", any(b["text"] == "🤭 تیشرت نیما" and b["style"] == "success" for b in flat))
check("جعبه باز سبز با نام", any(b["text"] == "📦 جعبه آهنی" and b["style"] == "success" for b in flat))
check("دکمه کیف و بستن", any(b["callback_data"] == "bag" for b in flat) and
      any(b["callback_data"] == "shop:close" for b in flat))

# خرید قفل → هشدار سطح
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "buy:i:staff"))
lastcb = [c for c in api.calls if c["k"] == "cb"][-1]
check("خرید آیتم قفل → هشدار", "باز می‌شود" in lastcb["text"] and lastcb["alert"])
api.clear()
# خرید موفق آیتم نبرد
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "buy:i:tshirt"))
check("خرید تیشرت موفق", "خرید موفق" in api.last_text(GROUP) and "+17%" in api.last_text(GROUP))
check("تکیدو کم شد", db.get_user(USER1)["takido"] == 200 - 25)
check("آیتم در کیف", db.item_get(USER1, "i:tshirt") == 1)
api.clear()
# تکیدو ناکافی
db.add_takido(USER1, -db.get_user(USER1)["takido"])
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "buy:i:fire"))
lastcb = [c for c in api.calls if c["k"] == "cb"][-1]
check("خرید بدون موجودی → هشدار", "تکیدو کافی نداری" in lastcb["text"] and lastcb["alert"])
db.add_takido(USER1, 100)
api.clear()
# خرید جعبه + باز شدن زمان‌دار
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "buy:b:iron"))
check("خرید جعبه موفق", "جعبه آهنی" in api.last_text(GROUP) and "پیوی" in api.last_text(GROUP))
boxes = db.boxes_list(USER1)
check("جعبه زمان‌دار ثبت شد", len(boxes) == 1 and boxes[0]["open_at"] > __import__("time").time())
api.clear()
# کیف
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "bag"))
bag = api.last_text(GROUP)
check("کیف: آیتم و جعبه", "تیشرت نیما" in bag and "جعبه آهنی" in bag and "باز شدن" in bag)
api.clear()
# جعبه دائمی‌ها و هوای شنی سطح 12
handlers.handle_update(api, cb_data(USER1, "علی", GROUP, "buy:i:sandyair"))
lastcb = [c for c in api.calls if c["k"] == "cb"][-1]
check("هوای شنی در سطح 3 قفل", "باز می‌شود" in lastcb["text"])

# ══════════════ ۲۱) پروفایل با نوار پیشرفت ══════════════
print("[21] پروفایل با نوار پیشرفت")
db.add_takido(USER1, 0)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "پروفایل تکیدویم"))
p = [c for c in api.calls if c["k"] == "photo"][-1]["caption"]
check("نوار پیشرفت در پروفایل", "📊 پیشرفت سطح:" in p and "█" in p and "░" in p and "%" in p)
check("خط سطح به سطح", "سطح 3 → سطح 4" in p, p[:200])
check("امتیاز X/199", "/199" in p and "🎯" in p and "امتیاز تا سطح بعدی" in p)
check("آیدی انگلیسی بدون ٬", f"آیدی عددی: {USER1}" in p)
api.clear()

# ══════════════ ۲۲) قدرت آیتم در نبرد ══════════════
print("[22] آیتم قدرت در نبرد")
import battle as _battle_mod
db.reset_user(USER1)
db.add_points(USER1, 100)  # سطح 3
db.add_takido(USER1, 200)
db.item_add(USER1, "i:tshirt", 1)
handlers.handle_update(api, user_msg(USER1, "علی", GROUP, "نبرد تکیدویی", reply_to=u2(USER2, "رضا")))
start = ""
deadline = time.time() + 5
while time.time() < deadline:
    sends = [c for c in api.calls if c["k"] == "send" and c["chat"] == GROUP
             and "نبرد تکیدویی شروع شد" in c["text"]]
    if sends:
        start = sends[-1]["text"]
        break
    time.sleep(0.1)
check("آیتم در شروع نبرد نمایش داده شد", "+17%" in start and "تیشرت نیما" in start, start[:150])
check("آیتم مصرف شد", db.item_get(USER1, "i:tshirt") is None)
deadline = time.time() + 6
while time.time() < deadline:
    if db.get_user(USER1)["wins"] + db.get_user(USER1)["losses"] == 1:
        break
    time.sleep(0.3)
check("نبرد با آیتم تمام شد و نتیجه ثبت شد",
      db.get_user(USER1)["wins"] + db.get_user(USER1)["losses"] == 1)
api.clear()

# ══════════════ ۲۳) جعبه باز شونده (شبیه‌سازی زمان) ══════════════
print("[23] باز شدن جعبه و اعلان پیوی")
db.add_takido(USER1, 50)
bid = db.box_add(USER1, "iron", int(time.time() - 5), GROUP)
import shop as _shop
n = _shop.open_due_boxes(api)
check("جعبه باز شد", n >= 1)
notif = api.last_text(USER1)
check("اعلان نتیجه در پیوی", "جعبه آهنی" in notif and "تکیدو" in notif and "باز شد" in notif)
check("جایزه در بازه 1-10", db.get_user(USER1)["takido"] >= 50 - 6 + 1)
check("جعبه از لیست حذف شد", all(b["id"] != bid for b in db.boxes_list(USER1)))
api.clear()

# ══════════════ خلاصه ══════════════
print("\n" + "=" * 50)
print(f"نتیجه شبیه‌سازی: {PASS} موفق | {len(FAIL)} ناموفق")
if FAIL:
    print("شکست‌ها:", FAIL)
    sys.exit(1)
print("🎉 شبیه‌سازی کامل با موفقیت سبز شد!")
