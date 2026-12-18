@echo off
cd /d "%~dp0"
py -c "import arabic_reshaper; from bidi.algorithm import get_display" >nul 2>&1
if errorlevel 1 (
    echo در حال نصب ابزارهای نمایش درست نوشته‌های فارسی...
    py -m pip install -r requirements.txt
    if errorlevel 1 (
        echo نصب ابزارهای لازم ناموفق بود. اتصال اینترنت و نصب Python را بررسی کنید.
        pause
        exit /b 1
    )
)
py main.py
if errorlevel 1 pause
