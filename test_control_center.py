import tempfile
import unittest
from unittest.mock import Mock, patch

import panel
from control_center import ControlCenter
from topics import Reports
from test_lcc import msg


class CenterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.api = Mock(bot_id=7)
        self.api.call.side_effect = lambda method, **kwargs: {
            "getMe": {"id": 7, "has_topics_enabled": True},
            "createForumTopic": {"message_thread_id": 25},
            "sendMessage": {"message_id": 34},
        }.get(method, True)
        self.reports = Reports(self.api, 42, tmp.name)
        self.center = self.reports.center = ControlCenter(self.reports)
        for name in ("tracker_status", "docker_status", "local_status"):
            mock = patch("control_center." + name, return_value="OK")
            mock.start()
            self.addCleanup(mock.stop)
        self.center.open()
        self.query = {"from": msg()["from"], "message": dict(msg(), message_id=34,
                      message_thread_id=25), "id": "test"}

    def test_restore_and_navigation(self):
        self.assertEqual(self.center.path.stat().st_mode & 0o777, 0o600)
        self.reports.center = ControlCenter(self.reports)
        self.reports.center.open()
        for action in ["lcc:speed", "lcc:time", "lcc:speed", "lcc:home", "tracker:open", "lcc:home"]:
            panel.callback(self.query | {"data": action}, 42, self.reports)
        methods = [c.args[0] for c in self.api.call.call_args_list]
        self.assertEqual(methods.count("createForumTopic"), 1)
        self.assertEqual(methods.count("sendMessage"), 1)
        self.assertEqual(methods.count("pinChatMessage"), 1)
        self.assertEqual(methods.count("editMessageText"), 7)
        for c in self.api.call.call_args_list:
            if c.args[0] in ("editMessageText", "pinChatMessage"):
                self.assertEqual(c.kwargs["message_id"], 34)
        self.assertIsNone(panel.starter.pending)

    def test_stale_buttons_and_reserved_topic(self):
        with self.assertRaises(ValueError):
            self.reports.bind("speedtest", 25)
        with patch.object(panel.timer, "control") as control:
            for override in ({"message_id": 35}, {"message_thread_id": 29}):
                panel.callback(self.query | {"data": "lcc:stop",
                               "message": self.query["message"] | override}, 42, self.reports)
            control.assert_not_called()

    def test_no_fallback_after_edit_failure(self):
        self.api.call.reset_mock()
        self.api.call.side_effect = OSError()
        with self.assertRaises(OSError):
            self.center.show("home")
        self.assertEqual(self.api.call.call_args.args[0], "editMessageText")
        self.api.call.assert_called_once()
