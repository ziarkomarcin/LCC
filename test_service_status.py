from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import panel
from service_status import BootNotice, summary
from test_lcc import msg


class StatusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.reports = Mock(directory=self.directory, owner=42)
        self.query = {"from": msg()["from"], "message": msg(), "id": "q", "data": "lcc:stop"}

    def test_stop_topic_only(self):
        panel.callback(self.query, 42, self.reports)
        topic, text = self.reports.report.call_args.args
        self.assertEqual(topic, "speedtest")
        self.assertIn("Oczekuje", text)
        self.reports.api.call.assert_called_once()

    def test_no_stop_fallback(self):
        self.reports.load.return_value = False
        panel.callback(self.query, 42, self.reports)
        self.reports.report.assert_not_called()
        self.assertEqual(self.reports.api.call.call_args.args[0], "answerCallbackQuery")

    @patch("service_status.HTTPConnection")
    def test_once_per_boot_in_general(self, connection):
        connection.return_value.request.side_effect = ConnectionRefusedError()
        for _ in range(2):
            BootNotice(self.reports).poll()
        self.reports.api.call.assert_called_once()
        params = self.reports.api.call.call_args.kwargs
        self.assertEqual(params["chat_id"], 42)
        self.assertNotIn("message_thread_id", params)
        self.assertIn("wyłączony", params["text"])
        self.assertIn("niedostępny", params["text"])

    @patch("service_status.HTTPConnection")
    def test_retry_after_network_failure(self, connection):
        connection.return_value.getresponse.return_value.status = 200
        self.reports.api.call.side_effect = [OSError(), True]
        notice = BootNotice(self.reports)
        notice.poll()
        self.assertFalse((self.directory / "startup.last").exists())
        notice.retry_at = 0
        notice.poll()
        self.assertTrue(notice.done)
        self.assertIn("dostępny", summary(self.directory))
