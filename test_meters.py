import unittest
from unittest.mock import patch

from disk_health import metrics
from meters import bar
import speed_reports


class MeterTests(unittest.TestCase):
    def test_scale(self):
        self.assertEqual(bar(0), "\n" + "▱" * 10)
        self.assertEqual(bar(1, 2), "\n" + "▰" * 5 + "▱" * 5)
        self.assertEqual(bar(105), bar(100))

    def test_missing(self):
        for value in (None, "—", "nan", float("inf"), -1, True):
            self.assertEqual(bar(value), "")
        self.assertEqual(bar(2, 0), "")

    def test_wear(self):
        text = metrics({"critical_warning": 0, "percentage_used": 105})
        self.assertIn("105%" + bar(100), text)
        self.assertNotIn("—" + bar(0), text)

    @patch("speed_reports.time.time", return_value=1000)
    def test_interval(self, clock):
        with patch.object(speed_reports.timer, "period", 1800), patch.object(
                speed_reports.timer, "due", 1900):
            self.assertIn(bar(50), speed_reports.schedule(None))
