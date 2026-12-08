from unittest import TestCase
from unittest.mock import Mock

from core.output_control import CONFIRM_TIMEOUT, OutputControl, OutputRequest


class OutputControlTests(TestCase):
    def setUp(self):
        self.controls = OutputControl()
        self.controls.start_session(100)
        self.send = Mock()
        self.result = Mock()

    def test_waits_for_matching_report_and_does_not_send_again(self):
        self.controls.observe({"usb_switch": False}, 101, self.result)
        self.assertTrue(self.controls.submit(OutputRequest(1, "usb_switch", False, 102)))
        self.assertFalse(self.controls.submit(OutputRequest(2, "usb_switch", False, 102)))
        self.controls.service(102, self.send, self.result)
        self.controls.service(103, self.send, self.result)
        self.send.assert_called_once_with(44, True)
        self.controls.observe({"usb_switch": False, "dc_switch": True}, 104, self.result)
        self.result.assert_not_called()
        self.controls.observe({"usb_switch": True}, 105, self.result)
        self.result.assert_called_once_with(1, "")

    def test_ac_off_requires_confirmation_and_fresh_unchanged_state(self):
        self.controls.observe({"ac_switch": True}, 101, self.result)
        self.controls.submit(OutputRequest(1, "ac_switch", True, 102))
        self.controls.service(103, self.send, self.result)
        self.assertIn("confirmation", self.result.call_args.args[1])
        self.controls.submit(OutputRequest(2, "ac_switch", True, 131, True))
        self.controls.service(132, self.send, self.result)
        self.assertIn("current", self.result.call_args.args[1])
        self.controls.observe({"ac_switch": False}, 133, self.result)
        self.controls.submit(OutputRequest(3, "ac_switch", True, 134, True))
        self.controls.service(134, self.send, self.result)
        self.send.assert_not_called()
        self.assertIn("changed", self.result.call_args.args[1])

    def test_cooldown_rejects_rapid_repeat_even_after_confirmation(self):
        self.controls.observe({"dc_switch": False}, 101, self.result)
        self.controls.submit(OutputRequest(1, "dc_switch", False, 102))
        self.controls.service(102, self.send, self.result)
        self.controls.observe({"dc_switch": True}, 102.1, self.result)
        self.controls.submit(OutputRequest(2, "dc_switch", True, 102.2))
        self.controls.service(102.3, self.send, self.result)
        self.send.assert_called_once_with(46, True)
        self.assertIn("Wait briefly", self.result.call_args.args[1])

    def test_confirmation_timeout_and_disconnect_do_not_retry(self):
        self.controls.observe({"ac_switch": True}, 101, self.result)
        self.controls.submit(OutputRequest(1, "ac_switch", True, 102, True))
        self.controls.service(102, self.send, self.result)
        self.controls.service(102 + CONFIRM_TIMEOUT, self.send, self.result)
        self.send.assert_called_once_with(43, False)
        self.assertIn("did not confirm", self.result.call_args.args[1])
        self.controls.end_session(self.result)
        self.controls.start_session(114)
        self.controls.observe({"ac_switch": True}, 114, self.result)
        self.controls.submit(OutputRequest(2, "ac_switch", True, 113, True))
        self.controls.service(115, self.send, self.result)
        self.send.assert_called_once()
        self.assertIn("connection changed", self.result.call_args.args[1])
