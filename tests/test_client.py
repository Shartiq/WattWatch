import base64
import unittest
from unittest.mock import Mock, patch

from core.client import StationClient
from core.output_control import OutputRequest
from core.protocol import Packet, StationProtocol


class ClientTests(unittest.TestCase):
    def setUp(self):
        test_key = base64.b64encode(bytes(16)).decode("ascii")
        self.client = StationClient("192.0.2.1", test_key)

    def test_station_ping_gets_an_empty_pong(self):
        with patch.object(self.client, "send_packet") as send:
            changes = self.client.process_packet(Packet(StationProtocol.CMD_PING, 1, b""))
        self.assertEqual(changes, {})
        send.assert_called_once_with(StationProtocol.CMD_PONG)

    def test_output_write_uses_encrypted_boolean_ttlv_and_readback(self):
        with patch.object(self.client, "send_packet") as send:
            self.client._write_output(43, False)
        write, read = send.call_args_list
        self.assertEqual(write.args, (StationProtocol.CMD_WRITE, bytes.fromhex("0158")))
        self.assertTrue(write.kwargs["encrypt"])
        self.assertEqual(read.args[0], StationProtocol.CMD_READ)

    def test_generic_ack_does_not_complete_output_request(self):
        self.client._authenticated = True
        self.client._last_rearm = 100
        self.client._last_received = 100
        self.client._outputs.start_session(100)
        result = Mock()
        self.client._outputs.observe({"dc_switch": False}, 101, result)
        self.client.request_output(OutputRequest(1, "dc_switch", False, 102))
        ack = Packet(StationProtocol.CMD_ACK, 42, b"")
        report = Packet(StationProtocol.CMD_REPORT, 43, b"")
        with (
            patch("core.client.time.monotonic", return_value=103),
            patch.object(self.client, "receive_packets", side_effect=[[ack], [report]]),
            patch.object(self.client, "decode_payload", return_value={46: True}),
            patch.object(self.client, "_write_output") as write,
        ):
            self.client.tick(on_output_result=result)
            result.assert_not_called()
            self.assertEqual(self.client.tick(on_output_result=result), {"dc_switch": True})
        write.assert_called_once_with(46, True)
        result.assert_called_once_with(1, "")

    def test_rearm_only_sends_the_reporting_subscription_and_read(self):
        with patch.object(self.client, "send_packet") as send:
            self.client.rearm()

        calls = send.call_args_list
        self.assertEqual(
            [call.args[0] for call in calls],
            [StationProtocol.CMD_WRITE, StationProtocol.CMD_READ, StationProtocol.CMD_HB],
        )
        self.assertEqual(calls[0].args[1], bytes.fromhex("03 22 00 03"))
        self.assertTrue(all(call.kwargs["encrypt"] for call in calls))

    def test_read_timeout_is_based_on_last_station_traffic(self):
        self.client._socket = Mock()
        self.client._last_received = 100.0
        with patch("core.client.time.monotonic", return_value=189.9):
            self.client.check_connection()
        with patch("core.client.time.monotonic", return_value=190.0):
            with self.assertRaises(ConnectionError):
                self.client.check_connection()
