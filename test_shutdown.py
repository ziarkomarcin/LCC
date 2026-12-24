from unittest import TestCase
from unittest.mock import Mock, patch

import panel
from controller import stop_tracker as stop
from test_lcc import msg
from tracker_control import TrackerStart


class ShutdownTests(TestCase):
    def setUp(self):
        self.identity = "a" * 64
        self.system = patch.object(stop, "system").start()
        self.docker = patch.object(stop, "docker").start()
        self.state = patch.object(stop, "state", return_value="active").start()
        self.check = patch.object(stop, "independent", return_value=True).start()
        self.target = patch.object(stop, "target", side_effect=[
            (self.identity, True), (self.identity, False)]).start()
        self.addCleanup(patch.stopall)

    def test_idle(self):
        self.docker.side_effect = ["", self.identity, ""]
        stop.stop()
        self.docker.assert_any_call("stop", "--timeout", "12", self.identity)
        self.system.assert_called_once_with("stop", "docker.service", "docker.socket")

    def test_other_project(self):
        self.docker.side_effect = ["", self.identity + "\n" + "b" * 64]
        stop.stop()
        self.system.assert_not_called()

    def test_dependency(self):
        self.check.return_value = False
        stop.stop()
        self.system.assert_not_called()

    def test_already_off(self):
        self.state.return_value = "inactive"
        stop.stop()
        self.docker.assert_not_called()
        self.system.assert_not_called()

    def test_ambiguous(self):
        self.target.side_effect = ValueError()
        with self.assertRaises(ValueError):
            stop.stop()
        self.system.assert_not_called()
        self.docker.assert_not_called()

    @patch("tracker_control.docker_status", return_value="Docker · wyłączony")
    @patch("tracker_control.record_mode")
    @patch("tracker_control.subprocess.run")
    def test_confirmation(self, run, record, status):
        reports = Mock(ids={"speedtest": 8})
        query = {"from": msg()["from"], "message": msg(), "id": "test", "data": "off:open"}
        with patch.object(panel, "stopper", TrackerStart(shutdown=True)) as handler:
            panel.callback(query, 42, reports)
            run.assert_not_called()
            query["data"] = "off:go:" + handler.pending[0]
            panel.callback(query | {"from": msg(uid=99)["from"]}, 42, reports)
            run.assert_not_called()
            panel.callback(query, 42, reports)
            panel.callback(query, 42, reports)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], "lcc-tracker-stop.service")
            record.assert_called_once_with(reports.directory, "stop")
            reports.report.assert_called_once()
