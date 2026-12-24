"""Smoke tests ensuring BGAI.py and all 6 Streamlit pages compile cleanly."""

import ast
import os
import py_compile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE_FILES = [
    "BGAI.py",
    os.path.join("pages", "01_Dashboard.py"),
    os.path.join("pages", "02_Analytics.py"),
    os.path.join("pages", "03_Predictions.py"),
    os.path.join("pages", "04_CRM.py"),
    os.path.join("pages", "05_Integrations.py"),
    os.path.join("pages", "06_Settings.py"),
]


class TestStreamlitSmoke(unittest.TestCase):
    def test_all_streamlit_files_compile(self):
        for rel_path in PAGE_FILES:
            full_path = os.path.join(ROOT_DIR, rel_path)
            self.assertTrue(os.path.isfile(full_path), f"Missing {rel_path}")
            py_compile.compile(full_path, doraise=True)

    def test_settings_page_imports_datetime(self):
        settings_path = os.path.join(ROOT_DIR, "pages", "06_Settings.py")
        with open(settings_path, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=settings_path)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.update(alias.name for alias in node.names)
        self.assertIn("datetime", imported)

    def test_no_raw_html_unescaped_user_interpolation_in_bgai(self):
        bgai_path = os.path.join(ROOT_DIR, "BGAI.py")
        with open(bgai_path, "r", encoding="utf-8") as fh:
            content = fh.read()
        self.assertIn("html.escape", content)
        self.assertNotIn("traceback.format_exc()", content)

    def test_streamlit_apptest_login_screen(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(os.path.join(ROOT_DIR, "BGAI.py"), default_timeout=20)
        at.run()
        self.assertFalse(at.exception, f"BGAI.py raised exception: {at.exception}")
        self.assertTrue(len(at.tabs) >= 2)


if __name__ == "__main__":
    unittest.main()
