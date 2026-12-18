# -*- coding: utf-8 -*-
"""تبدیل تصویر PNG برنامه به فایل ICO چنداندازه برای ویندوز."""
from pathlib import Path
import sys

try:
    from PIL import Image, ImageOps
except ImportError:
    print("خطا: ابزار تبدیل تصویر نصب نیست. دستور نصب: python -m pip install pillow")
    raise SystemExit(1)

source = Path("iconapp") / "gadcpsicon.png"
target = Path("iconapp") / "gadcpsicon.ico"

if not source.is_file():
    print(f"خطا: تصویر آیکن پیدا نشد: {source}")
    raise SystemExit(1)

try:
    with Image.open(source) as opened:
        image = opened.convert("RGBA")
except Exception as exc:
    print(f"خطا: بازکردن تصویر PNG ممکن نشد: {exc}")
    raise SystemExit(1)

sizes = [16, 24, 32, 48, 64, 128, 256]
frames = []
for size in sizes:
    fitted = ImageOps.contain(image, (size, size), method=Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2))
    frames.append(canvas)

try:
    frames[-1].save(target, format="ICO", sizes=[(n, n) for n in sizes])
except Exception as exc:
    print(f"خطا: ساخت فایل آیکن ویندوز ممکن نشد: {exc}")
    raise SystemExit(1)

print(f"آیکن ویندوز ساخته شد: {target}")
