import tempfile
import time
import unittest
from unittest.mock import Mock

import lcc
from test_lcc import msg
from topics import Reports


class TopicTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.api = Mock()
        self.sent = []
        self.created = []

        def call(method, **params):
            if method == "getMe":
                return {"id": 18, "has_topics_enabled": True}
            if method == "createForumTopic":
                self.created.append(params["name"])
                return {"message_thread_id": len(self.created) + 10}
            self.assertEqual(method, "sendMessage")
            self.sent.append(params)

        self.api.call.side_effect = call
        self.reports = Reports(self.api, 42, tmp.name)

    def command(self, cmd, **fields):
        message = dict(msg(cmd), date=int(time.time()))
        message.update(fields)
        lcc.handle(message, 42, self.reports)

    def test_create_once_and_restore(self):
        self.command("/topics")
        self.reports = Reports(self.api, 42, self.reports.directory)
        self.command("/topics")
        self.assertEqual(self.created, ["Speedtest", "Hardware", "Alerts"])
        self.assertEqual(self.reports.path.stat().st_mode & 0o777, 0o600)
        self.sent.clear()
        self.command("/test_reports")
        self.assertEqual([x.get("message_thread_id") for x in self.sent], [11,12,13,None])
        self.assertTrue(all(x["chat_id"] == 42 for x in self.sent))

    def test_owner_only(self):
        for m in [msg("/topics", uid=5), msg("/topics", kind="group")]:
            lcc.handle(dict(m, date=int(time.time())), 42, self.reports)
        self.api.call.assert_not_called()

    def test_disabled(self):
        self.api.call.side_effect = None
        self.api.call.return_value = {"id":18}
        self.command("/topics")
        self.assertIn("BotFather", self.api.call.call_args.kwargs["text"])

    def test_stale_command(self):
        self.command("/topics", date=1)
        self.assertFalse(self.created)
        self.assertIn("wygasło", self.sent[0]["text"])

    def test_rebind(self):
        self.command("/topics")
        self.command("/bind hardware", message_thread_id=11)
        self.assertEqual(self.reports.ids["hardware"], 12)
        self.command("/bind hardware", message_thread_id=22)
        self.reports.report("hardware", "sample")
        self.assertEqual(self.sent[-1]["message_thread_id"], 22)

    def test_no_fallback(self):
        self.command("/test_reports")
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Brak dostarczenia", self.sent[0]["text"])
        self.command("/topics")
        self.api.call.reset_mock()
        self.api.call.side_effect = OSError()
        with self.assertRaises(OSError):
            self.reports.report("alerts", "sample")
        self.api.call.assert_called_once_with("sendMessage", chat_id=42,
                                              message_thread_id=13, text="sample")

    def test_thread_reply(self):
        self.command("/ping", message_thread_id=15)
        self.assertEqual(self.sent[0]["message_thread_id"], 15)
