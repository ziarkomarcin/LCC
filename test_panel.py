from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import lcc
import panel
from speed_reports import schedule
from tracker import record_mode
from test_lcc import msg
from test_speed_reports import ROW


class PanelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.reports = Mock(directory=self.directory)
        self.query = {"from": msg()["from"], "message": msg(), "id": "test", "data": "lcc:last"}

    def test_schedule(self):
        now = datetime.fromisoformat("2026-12-24T23:29:00+01:00").timestamp()
        self.assertIn("nieznany", schedule(self.directory))
        for mode, value in [("manual", "ręczny"), ("stop", "zatrzymany"),
                            ("60", "25.12 · 00:00"), ("30", "24.12 · 23:30")]:
            record_mode(self.directory, mode)
            self.assertIn(value, schedule(self.directory, now))
        self.assertIn("25.12 · 00:00", schedule(self.directory, now + 60))

    def test_menu(self):
        lcc.handle(dict(msg("/menu"), message_thread_id=10), 42, self.reports)
        kwargs = self.reports.api.call.call_args.kwargs
        self.assertIn("inline_keyboard", kwargs["reply_markup"])
        self.assertEqual(kwargs["message_thread_id"], 10)

    @patch("panel.latest", return_value=ROW)
    def test_last(self, latest):
        record_mode(self.directory, "manual")
        panel.callback(self.query, 42, self.reports)
        key, body = self.reports.report.call_args.args
        self.assertEqual(key, "speedtest")
        self.assertIn("tryb ręczny", body)
        self.assertEqual(self.reports.api.call.call_args.args[0], "answerCallbackQuery")

    @patch("panel.latest")
    def test_denied(self, latest):
        for change in [{"from": msg(uid=5)["from"]}, {"message": msg(kind="group")},
                       {"message": msg(uid=6)}, {"data": "lcc:run"},
                       {"from": {"id": 42, "is_bot": True}}]:
            panel.callback(self.query | change, 42, self.reports)
        latest.assert_not_called()
        self.reports.api.call.assert_not_called()

    def test_schedule_and_status_only_answer_callback(self):
        for action in ("lcc:time", "lcc:status"):
            panel.callback(self.query | {"data": action}, 42, self.reports)
            self.assertEqual(self.reports.api.call.call_args.args[0], "answerCallbackQuery")
        self.reports.report.assert_not_called()

    def test_callback_polling(self):
        api = Mock()
        api.call.return_value = [{"update_id": 1, "callback_query": self.query}]
        self.assertEqual(next(lcc.updates(api))["callback_query"], self.query)
        self.assertIn("callback_query", api.call.call_args.kwargs["allowed_updates"])
