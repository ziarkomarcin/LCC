from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from intervals import Intervals


class IntervalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.reports = Mock(directory=self.directory)
        self.mode = self.directory / "speedtest.mode"
        self.mode.write_text("manual")
        self.clock = patch("intervals.time.time", return_value=1000).start()
        self.run = patch("intervals.enqueue", return_value=True).start()
        self.addCleanup(patch.stopall)

    def test_cycles_and_stop(self):
        for index, seconds in enumerate((1800, 3600)):
            timer = Intervals()
            self.clock.return_value = 1000
            self.run.reset_mock()
            key = timer.options()[index]["callback_data"]
            timer.control(key, self.directory)
            self.run.assert_called_once()
            timer.control(key, self.directory)
            self.clock.return_value += seconds - 1
            timer.tick(self.reports)
            self.run.assert_called_once()
            self.clock.return_value += 1
            timer.tick(self.reports)
            self.assertEqual(self.run.call_count, 2)
            self.assertEqual(timer.due, 1000 + 2 * seconds)
            timer.control("lcc:stop", self.directory)
            self.clock.return_value += seconds
            timer.tick(self.reports)
            self.assertEqual(self.run.call_count, 2)

    def test_expiry_duplicate_and_cooldown(self):
        timer = Intervals()
        key = timer.options()[0]["callback_data"]
        self.clock.return_value += 121
        timer.control(key, self.directory)
        self.run.assert_not_called()
        for i in [0, 0, 1]:
            timer.control(timer.options()[i]["callback_data"], self.directory)
        self.run.assert_called_once()
        self.assertEqual(timer.period, 1800)

    def test_conflict_and_failure(self):
        timer = Intervals()
        self.mode.write_text("60")
        timer.control(timer.options()[0]["callback_data"], self.directory)
        self.run.assert_not_called()
        self.assertFalse(timer.period)
        self.mode.write_text("manual")
        self.clock.return_value += 100
        timer.control(timer.options()[0]["callback_data"], self.directory)
        self.clock.return_value += 7205
        timer.tick(self.reports)
        self.run.assert_called_once()
        self.clock.return_value = timer.due
        self.run.return_value = False
        timer.tick(self.reports)
        self.assertFalse(timer.period)
        self.reports.report.assert_called_once()

    def test_once_preserves_schedule_and_rejects_replay(self):
        for period in (0, 1800, 3600):
            timer = Intervals()
            timer.period, timer.due = period, 1000 + period
            self.run.reset_mock()
            key = timer.single_button()
            timer.control(key, self.directory)
            timer.control(key, self.directory)
            timer.control(timer.single_button(), self.directory)
            self.run.assert_called_once()
            self.assertEqual((timer.period, timer.due), (period, 1000 + period))

    def test_once_expiry_and_near_scheduled_run(self):
        timer = Intervals()
        key = timer.single_button()
        self.clock.return_value += 60
        timer.control(key, self.directory)
        timer.period, timer.due = 1800, 1100
        timer.control(timer.single_button(), self.directory)
        self.run.assert_not_called()

    def test_once_cannot_set_schedule(self):
        timer = Intervals()
        token = timer.single_button()
        timer.control(token.replace("run:", "run:30:"), self.directory)
        self.run.assert_not_called()
        self.assertEqual(timer.period, 0)
