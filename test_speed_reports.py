from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from speed_reports import SpeedReports, render
from topics import Reports

ROW = dict(id=17, created_at="2025-01-01T14:00:00+00:00", failed=False,
           download=100.25, upload=22, ping=5, server_name="Example ISP", server_host="PRIVATE")


class Notifications(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.api = Mock()
        self.api.call.return_value = {"id": 7, "has_topics_enabled": True}
        self.reports = Reports(self.api, 42, self.directory)
        self.flag = self.directory / "speedtest.enabled"

    @patch("speed_reports.latest", return_value=ROW)
    def test_opt_in_and_restart(self, latest):
        SpeedReports(self.reports).poll()
        latest.assert_not_called()
        self.flag.touch()
        self.reports.load()
        self.reports.bind("speedtest", 11)
        self.api.reset_mock()
        SpeedReports(self.reports).poll()
        SpeedReports(self.reports).poll()
        self.assertEqual(self.api.call.call_count, 2)
        params = self.api.call.call_args.kwargs
        self.assertEqual((params["chat_id"], params["message_thread_id"]), (42, 11))
        self.assertEqual(params["parse_mode"], "HTML")
        self.assertIn("100.25 Mbps", params["text"])
        self.assertNotIn("PRIVATE", params["text"])

    @patch("speed_reports.latest", return_value=ROW)
    def test_missing_topic_and_throttle(self, latest):
        self.flag.touch()
        worker = SpeedReports(self.reports)
        worker.poll()
        worker.poll()
        latest.assert_called_once()
        self.api.call.assert_called_once_with("getMe")
        self.assertFalse((self.directory / "speedtest.last").exists())

    def test_invalid_metrics(self):
        for value in (True, -1, float("nan"), "PRIVATE"):
            with self.assertRaises(ValueError):
                render(dict(ROW, ping=value))
        self.assertIn("nie powiódł", render(dict(ROW, failed=True))[1])

    @patch("speed_reports.latest", return_value=ROW)
    def test_failed_delivery_retries(self, latest):
        self.flag.touch()
        self.reports.load()
        self.reports.bind("speedtest", 11)
        self.api.call.side_effect = [self.api.call.return_value, OSError()]
        SpeedReports(self.reports).poll()
        self.assertFalse((self.directory / "speedtest.last").exists())

    def test_mobile_text(self):
        for scheduled, label in [(True, "automatyczny"), (False, "ręczny")]:
            text = render(dict(ROW, scheduled=scheduled))[1]
            self.assertIn(label, text)
            self.assertNotIn("<pre>", text)
            self.assertNotIn("<code>", text)
            self.assertIn("Zmienność | <b>Jitter:</b> brak danych", text)
            self.assertIn("Serwer | <b>Server:</b> Example ISP", text)
            self.assertLess(text.index("Ping:"), text.index("Download:"))

    def test_optional_numbers(self):
        text = render(dict(ROW, jitter=0.6, packetLoss=0))[1]
        self.assertIn("Jitter:</b> 0.6 ms", text)
        self.assertIn("Packet loss:</b> 0 %", text)
        with self.assertRaises(ValueError):
            render(dict(ROW, packetLoss=101))

    def test_server_is_plain_text(self):
        text = render(dict(ROW, server_name="<b>A & B</b>"))[1]
        self.assertIn("&lt;b&gt;A &amp; B&lt;/b&gt;", text)
        self.assertNotIn("Injected", render(dict(ROW, server_name="ISP\nInjected"))[1])
