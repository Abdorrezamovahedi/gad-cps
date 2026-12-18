import importlib.util
import unittest

if importlib.util.find_spec("arabic_reshaper") and importlib.util.find_spec("bidi"):
    from gad_cps.persian_text import persian_display, persian_display_wrapped
else:
    persian_display = None


@unittest.skipIf(persian_display is None, "ابتدا وابستگی‌های requirements.txt را نصب کنید")
class PersianTextTests(unittest.TestCase):
    def test_persian_word_is_not_split_with_spaces(self):
        rendered = persian_display("سلام")
        self.assertNotIn(" ", rendered)
        self.assertTrue(rendered)

    def test_lines_are_preserved(self):
        rendered = persian_display("سلام\nخوبی")
        self.assertEqual(rendered.count("\n"), 1)

    def test_mixed_digits_and_latin_text_keep_their_content(self):
        rendered = persian_display("سرعت 20 CPS")
        for part in ("20", "CPS"):
            self.assertIn(part, rendered)

    def test_english_hotkey_and_product_name_are_preserved(self):
        rendered = persian_display("کلید F1 در برنامهٔ Gad Cps")
        for part in ("F1", "Gad Cps"):
            self.assertIn(part, rendered)

    def test_wrapped_lines_fit_the_available_width_and_keep_english_terms(self):
        class FakeFont:
            @staticmethod
            def measure(value):
                return len(value) * 8

        rendered = persian_display_wrapped(
            "این یک متن آزمایشی برای کلید F1 و سرعت CPS است",
            FakeFont(),
            120,
        )
        lines = [line for line in rendered.split("\n") if line]
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(FakeFont.measure(line) <= 120 for line in lines))
        self.assertIn("F1", rendered)
        self.assertIn("CPS", rendered)


if __name__ == "__main__":
    unittest.main()
