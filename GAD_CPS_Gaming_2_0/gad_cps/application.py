# -*- coding: utf-8 -*-
"""GAD CPS Gaming Edition - Windows only.

F1 arms/disarms the engine; E, T, /, Escape, Tab, and F8 manage key-based pauses.
A physical left/right click outside this window toggles only its matching engine.
No automatic clicking starts on launch or merely by arming.
"""

import ctypes
from ctypes import wintypes
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import font as tkfont
import webbrowser

from .config import (
    APP_NAME, DEFAULT_CPS, MAX_CPS, BG, PANEL, PANEL_2, GREEN, CYAN,
    TEXT, MUTED, RED, BORDER,
)
from .winapi import (
    WH_MOUSE_LL, WH_KEYBOARD_LL, HC_ACTION, WM_LBUTTONDOWN, WM_LBUTTONUP,
    WM_RBUTTONDOWN, WM_RBUTTONUP,
    WM_KEYDOWN, WM_SYSKEYDOWN, WM_KEYUP, WM_SYSKEYUP, WM_QUIT,
    VK_F1, VK_F8, VK_E, VK_T, VK_W, VK_A, VK_S, VK_D, VK_ESCAPE,
    VK_TAB, VK_RETURN, VK_OEM_2, SC_E, SC_T, SC_SLASH,
    SC_W, SC_A, SC_S, SC_D,
    LLMHF_INJECTED,
    LLKHF_INJECTED, GA_ROOT, INPUT_MOUSE, MOUSEEVENTF_LEFTDOWN,
    MOUSEEVENTF_LEFTUP, MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP,
    ERROR_ALREADY_EXISTS, POINT, MSLLHOOKSTRUCT, KBDLLHOOKSTRUCT,
    MOUSEINPUT, INPUT, HOOKPROC, user32, kernel32, win_error,
)




from .persian_text import persian_display, persian_display_wrapped

GUIDE_URL = "https://abdorrezamovahedi.github.io/gad-cps/text/text_for_app.html"

def resource_path(filename):
    # In a PyInstaller one-file build, bundled files are extracted under
    # _MEIPASS. In source mode, assets live at the project root.
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, filename)


class GADCPS:
    def __init__(self):
        self.lock = threading.RLock()
        self.events = queue.SimpleQueue()
        self.shutdown = threading.Event()
        self.engine_ready = False
        self.armed = False
        self.clicking = {"left": False, "right": False}
        self.pause_sources = {
            "inventory": False,
            "chat": False,
            "menu": False,
            "manual": False,
            "tab": False,
        }
        self._e_key_down = False
        self._escape_key_down = False
        self._f1_key_down = False
        self._f8_key_down = False
        self._tab_key_down = False
        # Physical mouse holds temporarily pause auto-clicking. The selected
        # click mode is preserved and resumes automatically on button-up.
        self.physical_buttons_down = {"left": False, "right": False}
        self.cps = int(DEFAULT_CPS)
        self.closing = False
        self.hook_thread_id = 0
        self.mouse_hook = None
        self.keyboard_hook = None
        self.hook_error = None
        self.app_hwnd = None
        self._last_f1 = 0.0
        self._mutex = kernel32.CreateMutexW(None, False, "Local\\Gad_Cps_Single_Instance")
        if not self._mutex:
            raise RuntimeError(win_error("ساخت قفل اجرای هم‌زمان ناموفق بود"))
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(self._mutex)
            raise RuntimeError("یک نمونه از برنامه در حال اجراست.")

        self.root = tk.Tk()
        self._build_ui()
        # Normalize Tk's HWND to the top-level native window used by hit-testing.
        raw_hwnd = self.root.winfo_id()
        self.app_hwnd = user32.GetAncestor(raw_hwnd, GA_ROOT) or raw_hwnd
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.hook_thread = threading.Thread(target=self._hook_worker, name="GAD-Hooks", daemon=True)
        self.hook_thread.start()
        self.click_thread = threading.Thread(target=self._click_scheduler, name="GAD-ClickScheduler", daemon=True)
        self.click_thread.start()
        self.root.after(15, self._drain_events)
        self.root.after(250, self._refresh_status)

    def _build_ui(self):
        root = self.root
        root.title(APP_NAME)
        root.geometry("560x740")
        root.resizable(False, False)
        root.configure(bg=BG)
        self.app_icon_image = None
        try:
            icon_path = resource_path(os.path.join("iconapp", "gadcpsicon.png"))
            self.app_icon_image = tk.PhotoImage(master=root, file=icon_path)
            root.iconphoto(True, self.app_icon_image)
        except Exception:
            # The icon is optional while editing the source project. The
            # Windows build script requires it before producing the EXE.
            self.app_icon_image = None

        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=28, pady=(18, 8))
        tk.Label(header, text="Gad Cps", font=("Tahoma", 27, "bold"), fg=GREEN, bg=BG).pack()
        tk.Label(header, text=persian_display("CPS  |  ابزار کلیک خودکار برای بازی"), font=("Tahoma", 10, "bold"), fg=CYAN, bg=BG).pack()

        panel = tk.Frame(root, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        panel.pack(fill="x", padx=28, pady=8)
        tk.Label(panel, text=persian_display("سرعت کلیک خودکار"), font=("Tahoma", 11, "bold"), fg=MUTED, bg=PANEL).pack(pady=(12, 5))
        self.cps_entry = tk.Entry(
            panel, font=("Tahoma", 24, "bold"), justify="center", bg=PANEL_2,
            fg=GREEN, insertbackground=GREEN, relief="flat", width=12,
        )
        self.cps_entry.insert(0, str(DEFAULT_CPS).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")))
        self.cps_entry.pack(ipady=6, pady=(0, 6))
        max_cps_fa = str(MAX_CPS).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
        tk.Label(
            panel, text=persian_display(f"تعداد کلیک در هر ثانیه (CPS)  |  حداکثر سرعت: {max_cps_fa}"),
            font=("Tahoma", 9, "bold"), fg=MUTED, bg=PANEL,
        ).pack(pady=(0, 12))

        modes = tk.Frame(root, bg=BG)
        modes.pack(fill="x", padx=28, pady=7)
        left = tk.Frame(modes, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        left.pack(side="left", expand=True, fill="both", padx=(0, 7))
        right = tk.Frame(modes, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        right.pack(side="left", expand=True, fill="both", padx=(7, 0))
        tk.Label(left, text=persian_display("کلیک چپ"), font=("Tahoma", 20, "bold"), fg=GREEN, bg=PANEL).pack(pady=(10, 2))
        tk.Label(left, text=persian_display("دکمهٔ چپ ماوس"), font=("Tahoma", 9), fg=MUTED, bg=PANEL).pack()
        self.left_state = tk.Label(left, text=persian_display("○ کلیک چپ: خاموش"), font=("Tahoma", 10, "bold"), fg=MUTED, bg=PANEL)
        self.left_state.pack(pady=(8, 12))
        tk.Label(right, text=persian_display("کلیک راست"), font=("Tahoma", 20, "bold"), fg=CYAN, bg=PANEL).pack(pady=(10, 2))
        tk.Label(right, text=persian_display("دکمهٔ راست ماوس"), font=("Tahoma", 9), fg=MUTED, bg=PANEL).pack()
        self.right_state = tk.Label(right, text=persian_display("○ کلیک راست: خاموش"), font=("Tahoma", 10, "bold"), fg=MUTED, bg=PANEL)
        self.right_state.pack(pady=(8, 12))

        self.master_button = tk.Button(
            root, text=persian_display("فعال‌سازی کلیک خودکار"), font=("Tahoma", 12, "bold"),
            fg="#06110B", bg=GREEN, activebackground="#76FFAA",
            activeforeground="#06110B", relief="flat", cursor="hand2",
            width=23, pady=10, command=self.toggle_arm,
        )
        self.master_button.pack(pady=(8, 7))
        self.status_label = tk.Label(root, text=persian_display("در حال آماده‌سازی..."), font=("Tahoma", 10, "bold"), fg=MUTED, bg=BG)
        self.status_label.pack(pady=(2, 1))
        self.detail_font = tkfont.Font(root=root, family="Tahoma", size=9)
        initial_detail = (
            "برای فعال‌کردن کلیک خودکار F1 را بزنید و در بازی دکمهٔ ماوس را انتخاب کنید. "
            "مکث با E و ادامه با E دوباره یا Esc؛ T یا / چت را مکث می‌کند و Enter یا Esc ادامه می‌دهد. "
            "Esc منوی بازی را مکث می‌کند؛ Esc دوباره یا W/A/S/D ادامه می‌دهد. "
            "نگه‌داشتن Tab یا زدن F8 هم مکث می‌کند."
        )
        self.detail_label = tk.Label(
            root,
            text=persian_display_wrapped(initial_detail, self.detail_font, 488),
            font=self.detail_font, fg=MUTED, bg=BG, wraplength=0, justify="center",
        )
        self.detail_label.pack(pady=(4, 8))

        info = tk.Frame(root, bg=PANEL_2, highlightthickness=1, highlightbackground=BORDER)
        info.pack(fill="x", padx=28, pady=(2, 8))
        self.guide_link = tk.Label(
            info, text=persian_display("برای راهنمای برنامه کلیک کنید"),
            font=("Tahoma", 10, "underline"), fg=CYAN, bg=PANEL_2,
            cursor="hand2",
        )
        self.guide_link.pack(padx=14, pady=14)
        self.guide_link.bind(
            "<Button-1>", lambda _event: self._open_social_link(GUIDE_URL)
        )
        self.guide_link.bind("<Enter>", lambda _event: self.guide_link.config(fg=GREEN))
        self.guide_link.bind("<Leave>", lambda _event: self.guide_link.config(fg=CYAN))

        social = tk.Frame(root, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        social.pack(fill="x", padx=28, pady=(0, 8))
        tk.Label(
            social, text=persian_display("ما را در شبکه‌های اجتماعی دنبال کنید"),
            font=("Tahoma", 10, "bold"), fg=TEXT, bg=PANEL,
        ).pack(pady=(7, 4))
        social_items = tk.Frame(social, bg=PANEL)
        social_items.pack(fill="x", pady=(2, 8))
        self._add_social_link(social_items, "aparat", "کانال آپارات ما", "https://www.aparat.com/MASTERCRAFT12")
        self._add_social_link(social_items, "rubika", "کانال ما در روبیکا", "https://rubika.ir/gadcps12")

    def _add_social_link(self, parent, platform, label_text, url):
        card = tk.Frame(parent, bg=PANEL)
        card.pack(side="right", expand=True, padx=28)
        icon = tk.Canvas(card, width=34, height=34, bg=PANEL, highlightthickness=0)
        icon.pack(pady=(0, 2))
        if platform == "aparat":
            # نشان سادهٔ پخش برای آپارات
            icon.create_oval(3, 3, 31, 31, fill="#ED343B", outline="")
            icon.create_polygon(12, 9, 12, 25, 25, 17, fill="white", outline="")
            icon.create_oval(24, 2, 31, 9, fill="#FFB23E", outline="")
        else:
            # نشان بنفش با حباب گفت‌وگو برای روبیکا
            icon.create_oval(3, 3, 31, 31, fill="#7139C6", outline="")
            icon.create_oval(9, 9, 25, 23, outline="white", width=2)
            icon.create_polygon(11, 21, 8, 29, 17, 24, fill="white", outline="")
            icon.create_oval(12, 14, 15, 17, fill="white", outline="")
            icon.create_oval(19, 14, 22, 17, fill="white", outline="")
        link = tk.Label(
            card, text=persian_display(label_text), font=("Tahoma", 9, "underline"),
            fg=CYAN, bg=PANEL, cursor="hand2",
        )
        link.pack()
        link.bind("<Button-1>", lambda _event, target=url: self._open_social_link(target))
        link.bind("<Enter>", lambda _event: link.config(fg=GREEN))
        link.bind("<Leave>", lambda _event: link.config(fg=CYAN))
        icon.bind("<Button-1>", lambda _event, target=url: self._open_social_link(target))
        icon.configure(cursor="hand2")

    def _open_social_link(self, url):
        try:
            opened = webbrowser.open_new_tab(url)
            if opened:
                self._set_detail("پیوند در مرورگر باز شد.", GREEN)
            else:
                self._set_detail("بازکردن پیوند ممکن نشد؛ مرورگر خود را بررسی کنید.", RED)
        except Exception:
            self._set_detail("بازکردن پیوند ممکن نشد؛ مرورگر خود را بررسی کنید.", RED)

    def _set_detail(self, message, color=MUTED):
        if not self.closing:
            self.detail_label.config(text=persian_display_wrapped(message, self.detail_font, 488), fg=color)

    def _read_cps(self):
        try:
            value = int(self.cps_entry.get().strip())
        except (ValueError, tk.TclError):
            raise ValueError(f"سرعت باید عدد صحیحی بین ۱ تا {str(MAX_CPS).translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))} باشد.")
        if not 1 <= value <= MAX_CPS:
            raise ValueError(f"سرعت باید بین ۱ تا {str(MAX_CPS).translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))} باشد.")
        return value

    def toggle_arm(self):
        if self.closing:
            return
        if not self.engine_ready:
            self._set_detail("آماده‌سازی کامل نشده است؛ هنوز امکان فعال‌سازی وجود ندارد.", RED)
            return
        # Disarming must always remain possible, even if the CPS field
        # was changed to an invalid value while the engine was running.
        with self.lock:
            currently_armed = self.armed

        if currently_armed:
            with self.lock:
                self.armed = False
                self.clicking["left"] = False
                self.clicking["right"] = False
                now_armed = False
        else:
            try:
                value = self._read_cps()
            except ValueError as exc:
                self._set_detail(str(exc), RED)
                return
            with self.lock:
                self.cps = value
                self.armed = True
                self.clicking["left"] = False
                self.clicking["right"] = False
                now_armed = True
        self._refresh_status()
        self._set_detail("قابلیت کلیک خودکار فعال شد؛ اکنون در بازی با دکمهٔ چپ یا راست ماوس، حالت دلخواه را انتخاب کنید." if now_armed else "قابلیت کلیک خودکار غیرفعال شد؛ همهٔ کلیک‌های خودکار متوقف شدند.", GREEN if now_armed else MUTED)

    def _toggle_button(self, button):
        if self.closing:
            return
        with self.lock:
            if not self.armed:
                return
            # A press selects its mode; pressing the already-selected button
            # keeps it selected so releasing the physical button resumes it.
            # Selecting the other button switches modes atomically. F1 remains
            # the master on/off control.
            if self.clicking[button]:
                active = True
            else:
                try:
                    value = self._read_cps()
                except ValueError as exc:
                    self._set_detail(str(exc), RED)
                    return
                self.cps = value
                other_button = "right" if button == "left" else "left"
                self.clicking[other_button] = False
                self.clicking[button] = True
                active = True
        self._refresh_status()
        label = "چپ" if button == "left" else "راست"
        self._set_detail(f"کلیک خودکارِ {label} {'روشن شد' if active else 'خاموش شد'}.", GREEN if active else MUTED)

    def _refresh_status(self):
        if self.closing:
            return
        with self.lock:
            armed = self.armed
            left = self.clicking["left"]
            right = self.clicking["right"]
            ready = self.engine_ready
            paused_sources = [name for name, active in self.pause_sources.items() if active]
            paused = bool(paused_sources)
        self.left_state.config(text=persian_display("● کلیک چپ: روشن" if left and armed else "○ کلیک چپ: خاموش"), fg=GREEN if left and armed else MUTED)
        self.right_state.config(text=persian_display("● کلیک راست: روشن" if right and armed else "○ کلیک راست: خاموش"), fg=CYAN if right and armed else MUTED)
        if not ready:
            self.status_label.config(text=persian_display("آماده نیست"), fg=RED)
            self.master_button.config(text=persian_display("فعال‌سازی کلیک خودکار"), state="disabled")
        elif armed and paused:
            reason_names = {
                "inventory": "E",
                "chat": "T or slash",
                "menu": "Esc",
                "manual": "F8",
                "tab": "Tab",
            }
            reasons = " | ".join(reason_names[name] for name in paused_sources)
            self.status_label.config(
                text=persian_display(
                    "\u06a9\u0644\u06cc\u06a9 \u062e\u0648\u062f\u06a9\u0627\u0631 \u0645\u06a9\u062b \u0627\u0633\u062a"
                    f" ({reasons})"
                ),
                fg=CYAN,
            )
            self.master_button.config(text=persian_display("\u063a\u06cc\u0631\u0641\u0639\u0627\u0644\u200c\u0633\u0627\u0632\u06cc \u06a9\u0644\u06cc\u06a9 \u062e\u0648\u062f\u06a9\u0627\u0631"), bg=RED, activebackground="#FF7890", state="normal")
        elif armed:
            self.status_label.config(text=persian_display("کلیک خودکار فعال است"), fg=GREEN)
            self.master_button.config(text=persian_display("غیرفعال‌سازی کلیک خودکار"), bg=RED, activebackground="#FF7890", state="normal")
        else:
            self.status_label.config(text=persian_display("کلیک خودکار غیرفعال است"), fg=MUTED)
            self.master_button.config(text=persian_display("فعال‌سازی کلیک خودکار"), bg=GREEN, activebackground="#76FFAA", state="normal")
        self.root.after(250, self._refresh_status)

    def _is_app_window(self, x, y):
        try:
            point = POINT(x, y)
            hwnd = user32.WindowFromPoint(point)
            if not hwnd:
                return False
            top = user32.GetAncestor(hwnd, GA_ROOT)
            return bool(top and int(top) == int(self.app_hwnd))
        except Exception:
            # Fail closed: if hit-testing fails, don't interpret it as a game click.
            return True

    def _mouse_proc(self, n_code, w_param, l_param):
        if n_code == HC_ACTION and not self.shutdown.is_set():
            try:
                info = ctypes.cast(l_param, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                if not (info.flags & LLMHF_INJECTED):
                    # A physical press keeps the clicker paused until its
                    # matching release. Down still selects/toggles the mode.
                    if w_param == WM_LBUTTONDOWN:
                        if not self._is_app_window(info.pt.x, info.pt.y):
                            with self.lock:
                                self.physical_buttons_down["left"] = True
                        self.events.put(("mouse", ("left", info.pt.x, info.pt.y)))
                    elif w_param == WM_RBUTTONDOWN:
                        if not self._is_app_window(info.pt.x, info.pt.y):
                            with self.lock:
                                self.physical_buttons_down["right"] = True
                        self.events.put(("mouse", ("right", info.pt.x, info.pt.y)))
                    elif w_param == WM_LBUTTONUP:
                        with self.lock:
                            self.physical_buttons_down["left"] = False
                    elif w_param == WM_RBUTTONUP:
                        with self.lock:
                            self.physical_buttons_down["right"] = False
            except Exception:
                pass
        return user32.CallNextHookEx(self.mouse_hook, n_code, w_param, l_param)

    def _keyboard_proc(self, n_code, w_param, l_param):
        if n_code == HC_ACTION and not self.shutdown.is_set():
            try:
                info = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if info.flags & LLKHF_INJECTED:
                    return user32.CallNextHookEx(self.keyboard_hook, n_code, w_param, l_param)
                is_key_down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_key_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
                key = info.vkCode
                scan = info.scanCode

                if key == VK_F1:
                    if is_key_down:
                        if not self._f1_key_down:
                            self._f1_key_down = True
                            self.events.put(("hotkey", "F1"))
                        return 1  # Consume F1 so it cannot trigger an in-game action.
                    if is_key_up:
                        self._f1_key_down = False
                        return 1

                # F8 is reserved as a pause toggle and consumed to avoid also
                # changing Minecraft's smooth-camera setting.
                if key == VK_F8:
                    if is_key_down and not self._f8_key_down:
                        self._f8_key_down = True
                        with self.lock:
                            self.pause_sources["manual"] = not self.pause_sources["manual"]
                    elif is_key_up:
                        self._f8_key_down = False
                    return 1

                if key == VK_E or scan == SC_E:
                    if is_key_down and not self._e_key_down:
                        self._e_key_down = True
                        with self.lock:
                            # E typed into a chat opened with T or / is text,
                            # so it must not toggle the inventory pause.
                            if not self.pause_sources["chat"]:
                                self.pause_sources["inventory"] = not self.pause_sources["inventory"]
                    elif is_key_up:
                        self._e_key_down = False
                elif (key in (VK_T, VK_OEM_2) or scan in (SC_T, SC_SLASH)) and is_key_down:
                    # Set, rather than toggle: typing T or / into an open chat
                    # must not accidentally resume auto-clicking.
                    with self.lock:
                        self.pause_sources["chat"] = True
                elif key == VK_RETURN and is_key_down:
                    with self.lock:
                        self.pause_sources["chat"] = False
                elif (
                    key in (VK_W, VK_A, VK_S, VK_D)
                    or scan in (SC_W, SC_A, SC_S, SC_D)
                ) and is_key_down:
                    with self.lock:
                        self.pause_sources["menu"] = False
                elif key == VK_TAB:
                    if is_key_down and not self._tab_key_down:
                        self._tab_key_down = True
                        with self.lock:
                            self.pause_sources["tab"] = True
                    elif is_key_up:
                        self._tab_key_down = False
                        with self.lock:
                            self.pause_sources["tab"] = False
                elif key == VK_ESCAPE:
                    if is_key_down and not self._escape_key_down:
                        self._escape_key_down = True
                        with self.lock:
                            sticky_pause = any(
                                self.pause_sources[name]
                                for name in ("inventory", "chat", "menu", "manual")
                            )
                            if sticky_pause:
                                for name in ("inventory", "chat", "menu", "manual"):
                                    self.pause_sources[name] = False
                            else:
                                self.pause_sources["menu"] = True
                    elif is_key_up:
                        self._escape_key_down = False
            except Exception:
                pass
        return user32.CallNextHookEx(self.keyboard_hook, n_code, w_param, l_param)

    def _hook_worker(self):
        self.hook_thread_id = kernel32.GetCurrentThreadId()
        module = kernel32.GetModuleHandleW(None)
        mouse_cb = HOOKPROC(self._mouse_proc)
        keyboard_cb = HOOKPROC(self._keyboard_proc)
        # Keep callback objects alive for the entire lifetime of their hooks.
        self._mouse_callback = mouse_cb
        self._keyboard_callback = keyboard_cb
        try:
            self.mouse_hook = user32.SetWindowsHookExW(WH_MOUSE_LL, mouse_cb, module, 0)
            if not self.mouse_hook:
                raise OSError(win_error("نصب دریافت‌کنندهٔ فرمان‌های ماوس ناموفق بود"))
            self.keyboard_hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, keyboard_cb, module, 0)
            if not self.keyboard_hook:
                raise OSError(win_error("راه‌اندازی دریافت فرمان‌های صفحه‌کلید ناموفق بود"))
            self.events.put(("ready", True))
            msg = wintypes.MSG()
            while not self.shutdown.is_set():
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            self.events.put(("hook_error", str(exc)))
        finally:
            if self.keyboard_hook:
                user32.UnhookWindowsHookEx(self.keyboard_hook)
                self.keyboard_hook = None
            if self.mouse_hook:
                user32.UnhookWindowsHookEx(self.mouse_hook)
                self.mouse_hook = None
            self.events.put(("hooks_closed", True))

    def _drain_events(self):
        if self.closing:
            return
        processed = 0
        while processed < 200:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            processed += 1
            if kind == "ready":
                self.engine_ready = True
                self._set_detail("دریافت فرمان‌های ماوس و صفحه‌کلید آماده است. برای فعال یا غیرفعال‌کردن کلیک خودکار، کلید F1 را فشار دهید.", GREEN)
                self._refresh_status()
            elif kind == "hook_error":
                self.engine_ready = False
                with self.lock:
                    self.armed = False
                    self.clicking["left"] = self.clicking["right"] = False
                self._set_detail(f"راه‌اندازی ورودی ناموفق بود: {value}", RED)
                self._refresh_status()
            elif kind == "mouse":
                button, x, y = value
                if not self._is_app_window(x, y):
                    self._toggle_button(button)
            elif kind == "runtime_error":
                self._set_detail("ارسال کلیک خودکار با مشکل روبه‌رو شد؛ آن حالت متوقف شد.", RED)
                self._refresh_status()
            elif kind == "hotkey":
                now = time.monotonic()
                if now - self._last_f1 > 0.25:
                    self._last_f1 = now
                    self.toggle_arm()
            elif kind == "hooks_closed":
                self.engine_ready = False
                self._refresh_status()
        self.root.after(15, self._drain_events)

    @staticmethod
    def _send_input(flags):
        item = INPUT()
        item.type = INPUT_MOUSE
        item.mi = MOUSEINPUT(0, 0, 0, flags, 0, 0)
        sent = user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))
        if sent != 1:
            raise OSError(win_error("ارسال ورودی ماوس ناموفق بود"))

    def _send_click_locked(self, button):
        # Caller holds self.lock; batch down/up so a physical press cannot be
        # interleaved between separate SendInput calls and released by our up.
        down, up = (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP) if button == "left" else (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP)
        items = (INPUT * 2)()
        items[0].type = INPUT_MOUSE
        items[0].mi = MOUSEINPUT(0, 0, 0, down, 0, 0)
        items[1].type = INPUT_MOUSE
        items[1].mi = MOUSEINPUT(0, 0, 0, up, 0, 0)
        sent = user32.SendInput(2, ctypes.cast(items, ctypes.POINTER(INPUT)), ctypes.sizeof(INPUT))
        if sent != 2:
            # If only the down event was accepted, best-effort release it.
            if sent == 1:
                try:
                    self._send_input(up)
                except Exception:
                    pass
            raise OSError(win_error("Ø§Ø±Ø³Ø§Ù„ Ú©Ù„ÛŒÚ© Ø®ÙˆØ¯Ú©Ø§Ø± Ù†Ø§Ù…ÙˆÙÙ‚ Ø¨ÙˆØ¯"))

    def _click_scheduler(self):
        next_due = {"left": 0.0, "right": 0.0}
        while not self.shutdown.is_set():
            now = time.perf_counter()
            did_work = False
            for button in ("left", "right"):
                error = None
                with self.lock:
                    physically_held = any(self.physical_buttons_down.values())
                    paused = any(self.pause_sources.values())
                    active = (
                        self.armed and self.clicking[button]
                        and not physically_held and not paused
                    )
                    rate = self.cps
                    if not active:
                        next_due[button] = now
                    elif now >= next_due[button]:
                        try:
                            self._send_click_locked(button)
                        except Exception as exc:
                            self.clicking[button] = False
                            error = str(exc)
                        interval = 1.0 / max(1, rate)
                        next_due[button] = max(next_due[button] + interval, time.perf_counter())
                        did_work = True
                if error:
                    self.events.put(("runtime_error", error))
            if not did_work:
                self.shutdown.wait(0.001)

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.shutdown.set()
        with self.lock:
            self.armed = False
            self.clicking["left"] = False
            self.clicking["right"] = False
            for source in self.pause_sources:
                self.pause_sources[source] = False
            self.physical_buttons_down["left"] = False
            self.physical_buttons_down["right"] = False
        tid = self.hook_thread_id
        if tid:
            user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        try:
            kernel32.CloseHandle(self._mutex)
        except Exception:
            pass


def main():
    try:
        app = GADCPS()
        app.root.mainloop()
    except Exception as exc:
        try:
            import tkinter.messagebox as messagebox
            messagebox.showerror(APP_NAME, persian_display("برنامه با خطا روبه‌رو شد و امکان اجرا وجود ندارد. لطفاً دوباره تلاش کنید."))
        except Exception:
            print(str(exc), file=sys.stderr)


