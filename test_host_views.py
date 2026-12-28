from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import host_views
import panel
from control_center import ControlCenter
from test_lcc import msg


class HostTests(unittest.TestCase):
    @patch("host_views.folders")
    def test_capacity_only(self, folders):
        self.assertIn("System /", host_views.storage())
        folders.assert_not_called()

    @patch("host_views.subprocess.run")
    def test_partial(self, run):
        run.side_effect = [Mock(returncode=0, stdout=b"2048\tprivate"), subprocess.TimeoutExpired("du", 1)]
        with patch.object(Path, "is_dir", side_effect=[True, True, False, False, False, False, False]), \
                patch.object(Path, "is_symlink", return_value=False):
            lines = host_views.folders(Path("/fixture"))
        self.assertEqual(lines[0], "Kosz · 2.0 KiB\n" + "▰" * 10)
        self.assertIn("Cache aplikacji", "\n".join(lines))
        self.assertNotIn("private", str(lines))

    @patch("host_views.time.sleep")
    @patch("host_views.time.monotonic", side_effect=[1, 1.25])
    @patch("host_views.cpu", side_effect=[0, 125000])
    def test_container(self, cpu, clock, sleep):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docker.service").mkdir()
            self.assertIn("Brak", host_views.containers(root))
            scope = root / ("docker-" + "a"*64 + ".scope")
            scope.mkdir()
            (scope / "memory.current").write_text("1048576")
            text = host_views.containers(root)
            self.assertIn("50.0%", text)
            self.assertIn("1.0 MiB", text)
            self.assertNotIn(scope.name, text)

    @patch("host_views.storage", return_value="sample")
    def test_callback(self, storage):
        reports = Mock(directory=Path("."), owner=42)
        reports.center = ControlCenter(reports)
        reports.center.thread, reports.center.message = 11, 77
        query = {"data": "storage:scan", "id": "test", "from": msg()["from"],
                 "message": dict(msg(), message_id=77, message_thread_id=11)}
        panel.callback(query | {"from": msg(uid=5)["from"]}, 42, reports)
        panel.callback(query | {"data": "storage:/tmp"}, 42, reports)
        storage.assert_not_called()
        panel.callback(query, 42, reports)
        panel.callback(query, 42, reports)
        storage.assert_called_once_with(True)

    @patch("control_center.docker_status", return_value="inactive")
    @patch("control_center.tracker_status", return_value="offline")
    @patch("control_center.schedule", return_value="manual")
    @patch("control_center.host_views.containers", return_value="none")
    def test_dashboard(self, containers, schedule, tracker, docker):
        reports = Mock(directory=Path("."), owner=42)
        center = ControlCenter(reports)
        center.message = 77
        center.host_view("docker:show")
        self.assertIn("inactive", reports.api.call.call_args.kwargs["text"])
        self.assertEqual(center.view, "docker")

    @patch("host_views.subprocess.run")
    def test_partial_size_and_cache_budget(self, run):
        run.side_effect = [Mock(returncode=1, stdout=b"4096\tprivate"),
                           Mock(returncode=0, stdout=b"1024\tprivate")]
        with patch.object(Path, "is_dir", side_effect=[True, False, False, False, False, True, False]), \
                patch.object(Path, "is_symlink", return_value=False):
            lines = host_views.folders(Path("/fixture"))
        self.assertIn("Cache pacmana · 4.0 KiB (odczyt częściowy)\n" + "▰" * 10, lines)
        self.assertIn("Cache aplikacji · 1.0 KiB\n▰▰▰▱▱▱▱▱▱▱", lines)
        self.assertGreater(run.call_args.kwargs["timeout"], 1.5)
        self.assertNotIn("private", str(lines))
