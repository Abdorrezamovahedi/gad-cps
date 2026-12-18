# -*- coding: utf-8 -*-
"""درست‌نمایی و خط‌بندی نوشته‌های فارسی برای ابزارهای گرافیکی."""

import arabic_reshaper
from bidi.algorithm import get_display


def persian_display(value):
    """شکل‌دهی حروف فارسی و تنظیم ترتیب دیداری راست‌به‌چپ، خط به خط."""
    rendered_lines = []
    for line in str(value).split("\n"):
        if not line:
            rendered_lines.append("")
            continue
        shaped = arabic_reshaper.reshape(line)
        rendered_lines.append(get_display(shaped, base_dir="R"))
    return "\n".join(rendered_lines)


def persian_display_wrapped(value, font, max_width):
    """متن را پیش از شکل‌دهی فارسی، بر اساس پهنای واقعی قلم خط‌بندی می‌کند.

    پس از تبدیل متن به ترتیب دیداری، نباید اجازه داد Tkinter دوباره آن را
    در میانهٔ واژه‌ها بشکند؛ چنین شکستنی باعث به‌هم‌ریختگی نوشته‌های فارسی
    و عبارت‌های ترکیبی مانند F1 و CPS می‌شود.

    پارامتر font باید شیء قلم Tkinter باشد و متد measure داشته باشد.
    خروجی از قبل شکل‌دهی شده است؛ بنابراین ویجت نمایش‌دهنده باید wraplength=0
    داشته باشد تا خط‌بندی دوباره انجام نشود.
    """
    if max_width <= 0:
        return persian_display(value)

    measure = font.measure
    rendered_lines = []

    for paragraph in str(value).split("\n"):
        words = paragraph.split()
        if not words:
            rendered_lines.append("")
            continue

        current_words = []
        for word in words:
            candidate_words = current_words + [word]
            candidate_logical = " ".join(candidate_words)
            candidate_visual = persian_display(candidate_logical)

            if current_words and measure(candidate_visual) > max_width:
                rendered_lines.append(persian_display(" ".join(current_words)))
                current_words = [word]
            else:
                current_words = candidate_words

        if current_words:
            rendered_lines.append(persian_display(" ".join(current_words)))

    return "\n".join(rendered_lines)
