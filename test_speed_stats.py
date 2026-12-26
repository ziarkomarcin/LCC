from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from speed_stats import summary


def row(identity, age, down=100):
    stamp = datetime.fromtimestamp(1000000 - age, timezone.utc).isoformat()
    return dict(id=identity, status="completed", download_bits=down * 1000000,
                upload_bits=20000000, ping=5, data={"timestamp": stamp})


def page(number, total, *rows):
    return {"meta": {"current_page": number, "last_page": total}, "data": rows}


@patch("speed_stats.time.time", return_value=1000000)
@patch("speed_stats.page")
class StatsTests(unittest.TestCase):
    def test_rolling_windows(self, get, clock):
        get.side_effect = [page(1, 2, row(1, 1, 120), row(2, 86400)),
                           page(2, 2, row(2, 86400), row(3, 604800, 80), row(4, 604801))]
        text = summary(None)
        self.assertIn("110.00 Mbps", text)
        self.assertIn("+20.0%", text)
        self.assertIn("100.00 Mbps", text)
        self.assertIn("pomiarów: 3", text)

    def test_no_valid_samples(self, get, clock):
        get.return_value = page(1, 1, row(1, -1), dict(row(2, 1), status="failed"),
                                dict(row(3, 2), ping=None))
        self.assertEqual(summary(None).count("brak pomiarów"), 2)

    def test_network_failure(self, get, clock):
        get.side_effect = TimeoutError()
        self.assertIn("Nie pobrano", summary(None))
