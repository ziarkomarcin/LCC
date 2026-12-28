from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import network_monitor as net
import panel
from control_center import ControlCenter
from test_lcc import msg


class NetworkTests(unittest.TestCase):
    @patch("network_monitor.run")
    def test_loss(self, run):
        run.return_value = "100% packet loss"
        self.assertIn("brak odpowiedzi", net.ping("test"))
        run.return_value = "0% packet loss\nrtt min/avg/max/mdev = 1/2.5/3/1 ms"
        self.assertEqual(net.ping("test"), "2.5 ms · 0%\n" + "▱" * 10)
        run.return_value = ""
        self.assertEqual(net.ping("test"), "niedostępny")

    def test_private(self):
        lines = net.wifi("SSID: private\n signal: -41 dBm\n freq: 5240.0\n tx bitrate: 1200.9 MBit/s")
        self.assertEqual(len(lines), 4)
        self.assertNotIn("private", str(lines))

    @patch("network_monitor.run", return_value='[{"dev":"../bad"}]')
    def test_invalid_route_stops_probes(self, run):
        self.assertIn("IPv4", net.snapshot())
        run.assert_called_once()

    @patch("network_monitor.snapshot", return_value="sample")
    def test_manual(self, snapshot):
        reports = Mock(directory=Path("."), owner=42)
        reports.center = ControlCenter(reports)
        reports.center.thread, reports.center.message = 11, 77
        query = {"data": "net:open", "id": "test", "from": msg()["from"],
                 "message": dict(msg(), message_id=77, message_thread_id=11)}
        panel.callback(query, 42, reports)
        self.assertEqual(reports.center.view, "network")
        query["data"] = "net:read"
        panel.callback(query | {"from": msg(uid=5)["from"]}, 42, reports)
        snapshot.assert_not_called()
        panel.callback(query, 42, reports)
        panel.callback(query, 42, reports)
        snapshot.assert_called_once()
