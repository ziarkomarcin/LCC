from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from control_center import HardwareCenter, ControlCenter
import hardware
import panel
from test_lcc import msg
from topics import Reports


class HardwareTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_cpu(self):
        self.assertEqual(hardware.utilization((100, 25), (200, 105)), "20.0%")
        self.assertEqual(hardware.utilization((100, 25), (100, 25)), "—")

    def test_memory(self):
        (self.root / "meminfo").write_text("MemTotal: 4194304 kB\nMemAvailable: 3145728 kB\n")
        with patch.object(hardware, "PROC", self.root):
            self.assertIn("1.0 / 4.0 GiB · 25%", hardware.memory())

    @patch("hardware.subprocess.run")
    def test_suspended_or_unknown_gpu(self, run):
        device = self.root / "class/drm/card1/device"
        (device / "power").mkdir(parents=True)
        (device / "vendor").write_text("0x10de")
        with patch.object(hardware, "SYS", self.root):
            self.assertIn("nieznany", hardware.gpu())
            (device / "power/runtime_status").write_text("suspended")
            self.assertIn("uśpiona", hardware.gpu())
        run.assert_not_called()

    def test_zero_rpm(self):
        chip = self.root / "class/hwmon/hwmon9"
        chip.mkdir(parents=True)
        (chip / "name").write_text("yogafan")
        (chip / "fan1_input").write_text("0")
        with patch.object(hardware, "SYS", self.root):
            self.assertIn("0 / — RPM", hardware.sensors())

    @patch("control_center.snapshot", return_value="sample")
    def test_bound_and_pinned(self, snapshot):
        api = Mock(bot_id=7)
        api.call.side_effect = lambda method, **kw: {
            "getMe": {"id": 7, "has_topics_enabled": True},
            "sendMessage": {"message_id": 88},
        }.get(method, True)
        reports = Reports(api, 42, self.root)
        reports.center = Mock()
        reports.center.matches.return_value = False
        reports.hardware = HardwareCenter(reports)
        with self.assertRaises(ValueError):
            reports.hardware.refresh(measure=True)
        snapshot.assert_not_called()
        reports.bind("hardware", 22)
        reports.hardware.refresh()
        reports.hardware = HardwareCenter(reports)
        reports.hardware.restore()
        query = {"data": "hw:measure", "id": "test", "from": msg()["from"],
                 "message": dict(msg(), message_id=88, message_thread_id=22)}
        panel.callback(query | {"from": msg(uid=5)["from"]}, 42, reports)
        snapshot.assert_not_called()
        panel.callback(query, 42, reports)
        panel.callback(query, 42, reports)
        snapshot.assert_called_once()
        calls = [c.args[0] for c in api.call.call_args_list]
        for method in ("sendMessage", "pinChatMessage", "editMessageText"):
            self.assertEqual(calls.count(method), 1)

    @patch("control_center.snapshot", return_value="sample")
    def test_control_center_manual_only(self, snapshot):
        api = Mock(bot_id=7)
        api.call.side_effect = lambda method, **kw: {
            "getMe": {"id": 7, "has_topics_enabled": True},
            "sendMessage": {"message_id": 88},
        }.get(method, True)
        reports = Reports(api, 42, self.root)
        reports.center = ControlCenter(reports)
        reports.center.thread, reports.center.message = 11, 77
        reports.load()
        reports.hardware = HardwareCenter(reports)
        reports.bind("hardware", 22)
        reports.hardware.refresh()
        query = {"data": "hw:open", "id": "test", "from": msg()["from"],
                 "message": dict(msg(), message_id=77, message_thread_id=11)}
        panel.callback(query, 42, reports)
        self.assertEqual(reports.center.view, "hardware")
        snapshot.assert_not_called()
        panel.callback(query | {"data": "hw:measure"}, 42, reports)
        edits = [c.kwargs["message_id"] for c in api.call.call_args_list
                 if c.args[0] == "editMessageText" and c.kwargs["text"] == "sample"]
        self.assertEqual(edits, [88, 77])
        panel.callback(query | {"data": "hw:measure",
                                "message": dict(msg(), message_id=88, message_thread_id=22)}, 42, reports)
        snapshot.assert_called_once()
