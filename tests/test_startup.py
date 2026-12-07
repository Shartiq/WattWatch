import os
import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch

from main import main


class StartupTests(unittest.TestCase):
    @patch("main.load_dotenv")
    def test_missing_config_is_reported_without_opening_qt(self, _load_dotenv):
        stderr = StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stderr(stderr):
            self.assertEqual(main(), 2)
        self.assertIn("OUKITEL_HOST", stderr.getvalue())
        self.assertIn("OUKITEL_AUTHKEY", stderr.getvalue())

    @patch("main.load_dotenv")
    def test_invalid_key_is_not_printed(self, _load_dotenv):
        invalid_key = "example-invalid-device-key"
        config = {"OUKITEL_HOST": "192.0.2.1", "OUKITEL_AUTHKEY": invalid_key}
        stderr = StringIO()
        with patch.dict(os.environ, config, clear=True), redirect_stderr(stderr):
            self.assertEqual(main(), 2)
        self.assertIn("Base64", stderr.getvalue())
        self.assertNotIn(invalid_key, stderr.getvalue())
