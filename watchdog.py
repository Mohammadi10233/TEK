# -*- coding: utf-8 -*-
"""واچ‌داگ بات TEK — شبکه ایمنی برای روشن ماندن دائمی بات.

روی گیت‌هاب هر ۲۰ دقیقه اجرا می‌شود: اگر هیچ رانِ فعلی/در صفی از tek.yml
نباشد، یک ران جدید dispatch می‌کند. (اگر self-dispatch یک بار شکست بخورد،
این اسکریپت بات را حداکثر تا ۲۰ دقیقه بعد دوباره زنده می‌کند.)
"""
import os
import sys
import time

import requests

PAT = os.environ.get("GH_PAT", "").strip()
REPO = os.environ.get("GH_REPO", "").strip()
API = "https://api.github.com"


def headers():
    return {
        "Authorization": f"Bearer {PAT}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def main():
    if not PAT or not REPO:
        print("GH_PAT/GH_REPO تنظیم نشده؛ خروج.")
        sys.exit(0)

    # پیدا کردن id ورک‌فلو tek.yml
    r = requests.get(f"{API}/repos/{REPO}/actions/workflows", headers=headers(), timeout=30)
    r.raise_for_status()
    wf_id = None
    for wf in r.json().get("workflows", []):
        if wf.get("path", "").endswith("tek.yml"):
            wf_id = wf["id"]
            break
    if not wf_id:
        print("ورک‌فلو tek.yml پیدا نشد؛ dispatch دستی انجام می‌شود.")
        _dispatch()
        return

    r = requests.get(f"{API}/repos/{REPO}/actions/workflows/{wf_id}/runs?per_page=10",
                     headers=headers(), timeout=30)
    r.raise_for_status()
    for run in r.json().get("workflow_runs", []):
        if run.get("status") in ("queued", "in_progress"):
            print(f"ران #{run.get('run_number')} هنوز {run['status']} است؛ همه چیز سالم.")
            return
    print("هیچ ران فعالی نیست؛ ران جدید ساخته می‌شود.")
    _dispatch()


def _dispatch():
    r = requests.post(f"{API}/repos/{REPO}/actions/workflows/tek.yml/dispatches",
                      headers=headers(), json={"ref": "main"}, timeout=30)
    if r.status_code == 204:
        print("ران جدید dispatch شد ✅")
    else:
        print(f"dispatch ناموفق: {r.status_code} {r.text[:300]}")
        sys.exit(1)


if __name__ == "__main__":
    time.sleep(2)
    main()
