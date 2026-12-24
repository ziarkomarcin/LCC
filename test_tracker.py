import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import tracker


class TrackerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "tracker.env"

    def test_init(self):
        with patch("getpass.getpass", return_value="sample-password-only"):
            tracker.initialize(self.path)
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                tracker.initialize(self.path)

    @patch("subprocess.run")
    def test_schedules(self, run):
        self.path.touch(mode=0o600)
        for action, cron in [("manual", ""), ("30", "*/30 * * * *"), ("60", "0 * * * *")]:
            tracker.compose(action, self.path)
            config = json.loads(run.call_args.kwargs["input"])
            service = config["services"]["tracker"]
            self.assertEqual(service["environment"]["SPEEDTEST_SCHEDULE"], cron)
            self.assertEqual(service["ports"], ["127.0.0.1:8765:80"])
            self.assertEqual(service["restart"], "no")
            self.assertEqual(service["volumes"], ["history:/config"])
            self.assertNotIn("ADMIN_PASSWORD", service["environment"])

    @patch("subprocess.run")
    def test_stop_without_credentials(self, run):
        tracker.compose("stop", self.path)
        command = run.call_args.args[0]
        self.assertIn("lcc-speedtest", command)
        self.assertEqual(command[-2:], ["stop", "tracker"])

    @patch("subprocess.run")
    def test_unsafe_permissions(self, run):
        self.path.touch()
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            tracker.compose("30", self.path)
        run.assert_not_called()

    @patch("sys.argv", ["tracker.py", "60"])
    @patch("subprocess.run")
    def test_inactive_engine(self, run):
        run.return_value.returncode = 3
        with self.assertRaises(SystemExit):
            tracker.main()
        run.assert_called_once_with(["systemctl", "is-active", "--quiet", "docker.service"])

    def test_compose_cli_validates_all_modes(self):
        import shutil
        import subprocess

        if not shutil.which("docker") or subprocess.run(
            ["docker", "compose", "version"], capture_output=True
        ).returncode:
            self.skipTest("Docker Compose unavailable")
        self.path.touch(mode=0o600)
        run = subprocess.run

        def validate(command, **kwargs):
            # Replace sudo and up with local schema validation, never contact the daemon.
            args = command[1:command.index("up")] + ["config", "--quiet"]
            return run(args, check=True, **kwargs)

        with patch("subprocess.run", validate):
            for mode in tracker.SCHEDULES:
                with self.subTest(mode=mode):
                    self.assertEqual(tracker.compose(mode, self.path), 0)

    @patch("sys.argv", ["tracker.py", "on"])
    @patch("tracker.compose", return_value=0)
    @patch("subprocess.run")
    def test_on_defaults_to_hourly(self, run, compose):
        run.return_value.returncode = 0
        self.assertEqual(tracker.main(), 0)
        compose.assert_called_once_with("60", tracker.CONFIG)
