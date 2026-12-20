# -*- coding: utf-8 -*-
"""ذخیره/بازیابی دیتابیس روی گیت‌هاب + ری‌استارت خودکار ران (مخصوص GitHub Actions).

دیتابیس رمزنگاری‌شده (Fernet) در مسیر data/backup.bin ریپو ذخیره می‌شود تا در
ریپوی عمومی هیچ داده شخصی قابل خواندن نباشد.
"""
import base64
import os
import time

import requests

import config

API = "https://api.github.com"


def available() -> bool:
    return bool(config.GH_PAT and config.GH_REPO and config.DB_KEY)


def _headers():
    return {
        "Authorization": f"Bearer {config.GH_PAT}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


# ---------- رمزنگاری ----------
def _fernet():
    from cryptography.fernet import Fernet
    return Fernet(config.DB_KEY.encode())


# ---------- ذخیره/بازیابی ----------
def restore() -> bool:
    """دیتابیس قبلی را از ریپو می‌گیرد و جایگزین دیتابیس محلی می‌کند."""
    if not available():
        return False
    url = f"{API}/repos/{config.GH_REPO}/contents/{config.DB_BACKUP_PATH_IN_REPO}"
    r = requests.get(url, headers=_headers(), timeout=30)
    if r.status_code != 200:
        print("[cloud] backup قبلی پیدا نشد؛ دیتابیس تازه ساخته می‌شود.")
        return False
    data = r.json()
    try:
        blob = base64.b64decode(data["content"])
        plain = _fernet().decrypt(blob)
        # restore الان قبل از db.init اجرا می‌شود؛ پس پوشه دیتا را خودش باید بسازد
        os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
        with open(config.DB_PATH, "wb") as f:
            f.write(plain)
        print(f"[cloud] دیتابیس از ریپو بازیابی شد ({len(plain)} بایت).")
        return True
    except Exception as e:
        print(f"[cloud] بازیابی ناموفق بود: {e}")
        return False


def save() -> bool:
    """دیتابیس را رمزنگاری و در ریپو commit می‌کند."""
    if not available():
        return False
    url = f"{API}/repos/{config.GH_REPO}/contents/{config.DB_BACKUP_PATH_IN_REPO}"
    with open(config.DB_PATH, "rb") as f:
        plain = f.read()
    blob = base64.b64encode(_fernet().encrypt(plain)).decode()

    sha = None
    r = requests.get(url, headers=_headers(), timeout=30)
    if r.status_code == 200:
        sha = r.json().get("sha")
    elif r.status_code != 404:
        print(f"[cloud] خطای گرفتن sha: {r.status_code}")
        return False

    for attempt in range(3):
        payload = {
            "message": "bot: encrypted db backup (auto)",
            "content": blob,
            "branch": "main",
        }
        if sha:
            payload["sha"] = sha
        rr = requests.put(url, headers=_headers(), json=payload, timeout=60)
        if rr.status_code in (200, 201):
            print(f"[cloud] بکاپ ذخیره شد ({len(plain)} بایت).")
            return True
        if rr.status_code == 409:  # تداخل؛ sha تازه می‌گیریم
            r2 = requests.get(url, headers=_headers(), timeout=30)
            sha = r2.json().get("sha") if r2.status_code == 200 else None
            continue
        print(f"[cloud] خطای ذخیره: {rr.status_code} {rr.text[:200]}")
        return False
    return False


# ---------- ری‌استارت خودکار ----------
def dispatch_restart() -> bool:
    """ران جدید workflow را شروع می‌کند (با PAT، چون GITHUB_TOKEN باعث recursion
    نمی‌شود در dispatch خارجی). خروجی True یعنی ران جدید تضمین شده."""
    url = f"{API}/repos/{config.GH_REPO}/actions/workflows/tek.yml/dispatches"
    for attempt in range(5):
        try:
            r = requests.post(url, headers=_headers(), json={"ref": "main"}, timeout=30)
            if r.status_code == 204:
                print("[restart] ران جدید با موفقیت dispatch شد! ✅")
                return True
            print(f"[restart] dispatch ناموفق: {r.status_code} {r.text[:200]}")
        except Exception as e:
            print(f"[restart] خطای شبکه: {e}")
        time.sleep(10)
    return False
