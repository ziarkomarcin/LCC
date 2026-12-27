import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from controller import disk_smart
from control_center import ControlCenter
import disk_health
import panel
from test_lcc import msg


class DiskTests(unittest.TestCase):
    def test_metrics(self):
        text = disk_health.metrics(dict(critical_warning=0, percentage_used=105,
                                        data_units_written=1953125, media_errors=1))
        self.assertIn("1.00 TB", text)
        self.assertIn("105%", text)
        self.assertIn("🟠", text)
        self.assertIn("🔴", disk_health.metrics(dict(critical_warning=2)))
        self.assertIn("nieznany", disk_health.metrics(dict(critical_warning=False)))

    @patch("controller.disk_smart.subprocess.run")
    def test_filter(self, run):
        log = dict(critical_warning=1, serial_number="hidden", power_cycles="invalid")
        run.return_value = Mock(returncode=8, stdout=json.dumps(
            {"nvme_smart_health_information_log": log}))
        self.assertEqual(disk_smart.counters(), {"critical_warning": 1})
        run.return_value.returncode = 2
        self.assertEqual(disk_smart.counters(), {})

    @patch("disk_health.telemetry", return_value={})
    def test_partial(self, telemetry):
        with tempfile.TemporaryDirectory() as tmp, patch.object(disk_health, "DEVICE", Path(tmp)):
            self.assertIn("niedostępny", disk_health.snapshot())
            telemetry.assert_not_called()
            (Path(tmp) / "model").write_text("A&B")
            text = disk_health.snapshot()
            self.assertIn("A&amp;B", text)
            self.assertIn("stan nieznany", text)

    @patch("disk_health.snapshot", return_value="sample")
    def test_manual(self, snapshot):
        reports = Mock(directory=Path("."), owner=42)
        reports.center = ControlCenter(reports)
        reports.center.thread, reports.center.message = 11, 77
        query = {"data": "disk:open", "id": "test", "from": msg()["from"],
                 "message": dict(msg(), message_id=77, message_thread_id=11)}
        panel.callback(query, 42, reports)
        self.assertEqual(reports.center.view, "disk")
        query["data"] = "disk:read"
        panel.callback(query | {"from": msg(uid=5)["from"]}, 42, reports)
        snapshot.assert_not_called()
        panel.callback(query, 42, reports)
        panel.callback(query, 42, reports)
        snapshot.assert_called_once()
