import unittest
from unittest.mock import Mock, patch

import panel
from controller import start_tracker
from tracker_control import TrackerStart
from test_lcc import msg


class StartTests(unittest.TestCase):
    @patch("controller.start_tracker.docker")
    def test_refuse_missing_duplicate_or_unsafe(self, docker):
        for identity in ("", "a" * 64 + "\n" + "b" * 64):
            docker.return_value = identity
            self.assertFalse(start_tracker.start())
        docker.side_effect = ["a" * 64, "unsafe"]
        self.assertFalse(start_tracker.start())
        self.assertFalse(any(c.args[0] == "start" for c in docker.call_args_list))

    @patch("controller.start_tracker.HTTPConnection")
    @patch("controller.start_tracker.docker")
    def test_start_by_id(self, docker, connection):
        identity = "b" * 64
        docker.side_effect = [identity, "lscr.io/linuxserver/speedtest-tracker:latest no manual 127.0.0.1:8765 false", ""]
        connection.return_value.getresponse.return_value.status = 200
        self.assertTrue(start_tracker.start())
        docker.assert_called_with("start", identity)

    @patch("tracker_control.record_mode")
    @patch("tracker_control.subprocess.run")
    def test_authorization_and_replay(self, run, record):
        reports = Mock(ids={"speedtest": 8})
        q = {"from": msg()["from"], "message": msg(), "id": "q", "data": "tracker:open"}
        with patch.object(panel, "starter", TrackerStart()) as starter:
            panel.callback(q | {"message": msg(kind="group")}, 42, reports)
            self.assertIsNone(starter.pending)
            panel.callback(q, 42, reports)
            q["data"] = "tracker:go:" + starter.pending[0]
            panel.callback(q | {"from": msg(uid=99)["from"]}, 42, reports)
            run.assert_not_called()
            panel.callback(q, 42, reports)
            panel.callback(q, 42, reports)
            run.assert_called_once()
            record.assert_called_once_with(reports.directory, "manual")
            self.assertEqual(reports.report.call_args.args[0], "speedtest")

    @patch("tracker_control.subprocess.run")
    def test_expired(self, run):
        starter = TrackerStart()
        starter.pending = ("abc", 1)
        starter.handle({"id": "q", "data": "tracker:go:abc"}, 42, Mock())
        run.assert_not_called()
