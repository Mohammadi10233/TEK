# -*- coding: utf-8 -*-
"""سیستم سطح بات نیما تکیدو — آستانه‌های امتیاز هر سطح (امتیاز لازم برای رسیدن به سطح)."""

# آستانه‌های مشخص‌شده توسط ادمین (سطح ۶ در جدول اولیه نبود؛ ۶۲۰ در نظر گرفته شد)
BASE_LEVELS = {
    2: 20, 3: 65, 4: 199, 5: 410, 6: 620, 7: 900, 8: 1700, 9: 2766,
    10: 3811, 11: 4999, 12: 6197, 13: 7346, 14: 8499, 15: 9641,
}

# تا سطح ۵۰ — از سطح ۱۶ به بعد هر سطح ۱۱۵۰ امتیاز بیشتر از قبلی
LEVELS = dict(BASE_LEVELS)
_prev = BASE_LEVELS[15]
for _lv in range(16, 51):
    _prev += 1150
    LEVELS[_lv] = _prev

MAX_LEVEL = 50


def level_for_points(points: int) -> int:
    """محاسبه سطح فعلی بر اساس امتیاز."""
    level = 1
    for lv in range(2, MAX_LEVEL + 1):
        if points >= LEVELS[lv]:
            level = lv
        else:
            break
    return level


def next_level_info(points: int):
    """(سطح بعدی، امتیاز لازم برای رسیدن به آن) یا (None, None) در سطح ۵۰."""
    cur = level_for_points(points)
    if cur >= MAX_LEVEL:
        return None, None
    nxt = cur + 1
    return nxt, LEVELS[nxt]
