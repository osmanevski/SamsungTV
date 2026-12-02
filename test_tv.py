import json
import socket
import unittest
from unittest.mock import Mock, patch

import tv


def frame(event, **data):
    payload = json.dumps({"event": event, **data}).encode()
    return bytes([0x81, len(payload)]) + payload


class ConnectionApprovalTests(unittest.TestCase):
    def make_ws(self, *frames):
        sock = Mock()
        sock.gettimeout.return_value = 35
        sock.recv.side_effect = [*frames, socket.timeout()]
        return tv.WS(sock)

    def test_remote_notifications_before_approval(self):
        ws = self.make_ws(
            frame("ms.remote.touchDisable"),
            frame("ms.remote.touchEnable")
            + frame("ms.channel.connect", data={"token": "test-token"}),
        )
        msg = tv._baglanti_onayi_bekle(ws)
        self.assertEqual(msg["data"]["token"], "test-token")
        ws.sock.settimeout.assert_called_with(35)

    def test_immediate_approval_from_handshake_buffer(self):
        ws = self.make_ws()
        ws.buf = frame("ms.channel.connect")
        self.assertEqual(tv._baglanti_onayi_bekle(ws)["event"], "ms.channel.connect")
        ws.sock.recv.assert_not_called()

    def test_rejection_is_not_skipped(self):
        ws = self.make_ws(frame("ms.channel.unauthorized"), frame("ms.channel.connect"))
        with self.assertRaisesRegex(RuntimeError, "ms.channel.unauthorized"):
            tv._baglanti_onayi_bekle(ws)
        self.assertEqual(ws.sock.recv.call_count, 1)
        ws.sock.settimeout.assert_called_with(35)

    def test_missing_approval_times_out(self):
        ws = self.make_ws(frame("ms.remote.touchDisable"))
        with self.assertRaisesRegex(RuntimeError, "zaman asimina"):
            tv._baglanti_onayi_bekle(ws)
        ws.sock.settimeout.assert_called_with(35)

    def test_notifications_do_not_restart_deadline(self):
        ws = self.make_ws(frame("ms.remote.touchDisable"), frame("ms.remote.touchEnable"))
        with patch.object(tv.time, "monotonic", side_effect=[0, 1, 20, 36]):
            with self.assertRaisesRegex(RuntimeError, "zaman asimina"):
                tv._baglanti_onayi_bekle(ws)
        self.assertEqual(ws.sock.recv.call_count, 2)
        self.assertEqual([call.args[0] for call in ws.sock.settimeout.call_args_list],
                         [34, 15, 35])


if __name__ == "__main__":
    unittest.main()
