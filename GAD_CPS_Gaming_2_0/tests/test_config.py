import unittest
from gad_cps.config import DEFAULT_CPS, MAX_CPS, APP_NAME

class ConfigTests(unittest.TestCase):
    def test_cps_defaults_are_valid(self):
        self.assertTrue(1 <= int(DEFAULT_CPS) <= MAX_CPS)

    def test_application_name_exists(self):
        self.assertEqual(APP_NAME, "Gad Cps")

if __name__ == "__main__":
    unittest.main()
