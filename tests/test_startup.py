import os
import unittest
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PySide6.QtCore import QLockFile

from core.device_setup import Device, test_connection as check_device_connection
from main import configured_device, run_application


class StartupTests(unittest.TestCase):
    def test_normal_startup_takes_and_releases_the_real_qt_lock(self):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            competing = QLockFile(str(data_dir / "monitor.lock"))
            args = SimpleNamespace(smoke_test=None)

            def during_start(_app, _args, _data_dir):
                self.assertFalse(competing.tryLock(0))
                return 17

            with patch("main.start_desktop", side_effect=during_start) as start:
                self.assertEqual(run_application(Mock(), args, data_dir), 17)
            start.assert_called_once()
            self.assertTrue(competing.tryLock(0))
            competing.unlock()

    def test_normal_startup_refuses_an_already_running_instance(self):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            existing = QLockFile(str(data_dir / "monitor.lock"))
            self.assertTrue(existing.tryLock(0))
            try:
                with patch("main.QMessageBox.information") as information, patch("main.start_desktop") as start:
                    self.assertEqual(run_application(Mock(), SimpleNamespace(smoke_test=None), data_dir), 1)
                information.assert_called_once()
                start.assert_not_called()
            finally:
                existing.unlock()

    @patch("main.load_dotenv")
    def test_missing_config_returns_none_for_wizard(self, _load_dotenv):
        vault = Mock()
        vault.load.return_value = None
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(configured_device(vault))
        vault.load.assert_called_once_with()

    @patch("main.load_dotenv")
    def test_invalid_key_is_not_exposed(self, _load_dotenv):
        invalid_key = "example-invalid-device-key"
        config = {"OUKITEL_HOST": "192.0.2.1", "OUKITEL_AUTHKEY": invalid_key}
        with patch.dict(os.environ, config, clear=True), self.assertRaises(ValueError) as result:
            configured_device(Mock())
        self.assertIn("Base64", str(result.exception))
        self.assertNotIn(invalid_key, str(result.exception))
        self.assertNotIn(invalid_key, repr(Device("192.0.2.1", invalid_key)))

    @patch("main.load_dotenv")
    def test_dotenv_override_does_not_access_the_vault(self, _load_dotenv):
        key = b64encode(bytes(16)).decode()
        vault = Mock()
        with patch.dict(os.environ, {"OUKITEL_HOST": "192.0.2.1", "OUKITEL_AUTHKEY": key}, clear=True):
            self.assertEqual(configured_device(vault), Device("192.0.2.1", key))
        vault.load.assert_not_called()

    @patch("core.device_setup.StationClient")
    def test_setup_requires_first_battery_and_never_toggles_outputs(self, station):
        client = station.return_value
        client.receive_packets.return_value = [object()]
        client.process_packet.return_value = {"battery_pct": 100}
        self.assertEqual(check_device_connection(Device("192.0.2.1", b64encode(bytes(16)).decode())), "")
        client.connect.assert_called_once_with()
        client.authenticate.assert_called_once_with()
        client.rearm.assert_called_once_with()
        client.request_output.assert_not_called()
        client.disconnect.assert_called_once_with()
