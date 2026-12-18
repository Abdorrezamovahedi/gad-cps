from pathlib import Path
import ast
import re
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
APPLICATION_SOURCE = (PROJECT_ROOT / "gad_cps" / "application.py").read_text(encoding="utf-8")
README_SOURCE = (PROJECT_ROOT / "README_FA.md").read_text(encoding="utf-8")
README_EXE_SOURCE = (PROJECT_ROOT / "README_EXE_FA.md").read_text(encoding="utf-8")


class UiCopyTests(unittest.TestCase):
    def test_technical_terms_keep_standard_latin_spelling(self):
        self.assertIn("F1", APPLICATION_SOURCE)
        self.assertIn("CPS", APPLICATION_SOURCE)
        self.assertNotIn("اف۱", APPLICATION_SOURCE)
        self.assertNotIn("اف1", APPLICATION_SOURCE)
        self.assertNotIn("سی‌پی‌اس", APPLICATION_SOURCE)

    def test_mouse_term_is_consistent(self):
        self.assertIn("ماوس", APPLICATION_SOURCE)
        self.assertNotIn("موشواره", APPLICATION_SOURCE)
        self.assertNotIn("موس", APPLICATION_SOURCE)

    def test_left_and_right_switch_logic_is_exclusive(self):
        self.assertIn('other_button = "right" if button == "left" else "left"', APPLICATION_SOURCE)
        self.assertIn("self.clicking[other_button] = False", APPLICATION_SOURCE)
        self.assertIn("self.clicking[button] = True", APPLICATION_SOURCE)

    def test_f1_wording_describes_disabling_autoclick_not_closing_app(self):
        self.assertIn("برای فعال یا غیرفعال‌کردن کلیک خودکار، کلید F1 را فشار دهید", APPLICATION_SOURCE)
        self.assertIn("قابلیت کلیک خودکار غیرفعال شد", APPLICATION_SOURCE)
        self.assertNotIn("برای توقف کامل برنامه، دوباره کلید", APPLICATION_SOURCE)

    def test_cps_description_is_clear(self):
        self.assertIn("تعداد کلیک در هر ثانیه (CPS)", APPLICATION_SOURCE)

    def test_social_links_keep_correct_labels_and_urls(self):
        self.assertIn("کانال آپارات ما", APPLICATION_SOURCE)
        self.assertIn("کانال ما در روبیکا", APPLICATION_SOURCE)
        self.assertIn("https://rubika.ir/gadcps12", APPLICATION_SOURCE)
        self.assertIn("https://www.aparat.com/MASTERCRAFT12", APPLICATION_SOURCE)

    def test_guide_is_replaced_by_the_requested_clickable_external_link(self):
        guide_url = "https://abdorrezamovahedi.github.io/gad-cps/text/text_for_app.html"
        self.assertIn(f'GUIDE_URL = "{guide_url}"', APPLICATION_SOURCE)
        self.assertIn('text=persian_display("برای راهنمای برنامه کلیک کنید")', APPLICATION_SOURCE)
        self.assertIn('"<Button-1>", lambda _event: self._open_social_link(GUIDE_URL)', APPLICATION_SOURCE)
        self.assertNotIn("راهنمای مرحله‌به‌مرحله", APPLICATION_SOURCE)
        self.assertNotIn("برنامه را باز نگه دارید و وارد بازی شوید", APPLICATION_SOURCE)
        self.assertIn(f'[برای راهنمای برنامه کلیک کنید]({guide_url})', README_SOURCE)
        self.assertNotIn("برای جابه‌جایی به کلیک خودکار راست", README_SOURCE)

    def test_guide_link_uses_rtl_renderer_and_hover_feedback(self):
        self.assertIn('text=persian_display("برای راهنمای برنامه کلیک کنید")', APPLICATION_SOURCE)
        self.assertIn('self.guide_link.bind("<Enter>"', APPLICATION_SOURCE)
        self.assertIn('self.guide_link.bind("<Leave>"', APPLICATION_SOURCE)

    def test_dynamic_detail_text_is_routed_through_rtl_helpers(self):
        self.assertIn("text=persian_display_wrapped(initial_detail, self.detail_font, 488)", APPLICATION_SOURCE)
        self.assertIn("self.detail_label.config(text=persian_display_wrapped(message, self.detail_font, 488)", APPLICATION_SOURCE)

    def test_every_persian_widget_text_is_passed_through_an_rtl_helper(self):
        tree = ast.parse(APPLICATION_SOURCE)
        helpers = {"persian_display", "persian_display_wrapped"}

        def contains_helper(node):
            return any(
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Name)
                and child.func.id in helpers
                for child in ast.walk(node)
            )

        widget_texts = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            is_widget = (
                isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "tk"
                and node.func.attr in {"Label", "Button"}
            )
            is_config = isinstance(node.func, ast.Attribute) and node.func.attr == "config"
            if not (is_widget or is_config):
                continue
            for keyword in node.keywords:
                if keyword.arg == "text":
                    widget_texts.append(keyword.value)

        self.assertTrue(widget_texts, "No Tkinter widget text found to audit")
        for value in widget_texts:
            source_segment = ast.get_source_segment(APPLICATION_SOURCE, value) or ""
            has_persian = bool(re.search(r"[\u0600-\u06FF]", source_segment))
            if has_persian or contains_helper(value):
                self.assertTrue(
                    contains_helper(value),
                    f"Widget text bypasses the Persian RTL renderer: {source_segment}",
                )

    def test_documentation_preserves_standard_python_name(self):
        self.assertIn("`Python`", README_SOURCE)
        self.assertIn("`Python`", README_EXE_SOURCE)

    def test_windows_builder_is_bom_free_and_creates_onefile_without_venv(self):
        builder = (PROJECT_ROOT / "Build_EXE.bat").read_bytes()
        self.assertFalse(builder.startswith(b"\xef\xbb\xbf"))
        text = builder.decode("ascii")
        self.assertNotIn(" -m venv ", text)
        self.assertIn("--onefile", text)
        self.assertIn("-m PyInstaller", text)
        self.assertIn('"Gad Cps.exe"', text)
        self.assertIn("pause >nul", text)

    def test_pyinstaller_assets_use_absolute_paths_with_build_spec_folder(self):
        builder = (PROJECT_ROOT / "Build_EXE.bat").read_text(encoding="utf-8")
        self.assertIn('set "ICON_PNG=%CD%\\iconapp\\gadcpsicon.png"', builder)
        self.assertIn('set "ICON_ICO=%CD%\\iconapp\\gadcpsicon.ico"', builder)
        self.assertIn('--icon "%ICON_ICO%"', builder)
        self.assertIn('--add-data "%ICON_PNG%;iconapp"', builder)


if __name__ == "__main__":
    unittest.main()
