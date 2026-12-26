import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from result_metrics import enrich
from speed_reports import render
from test_speed_reports import ROW


class MetricsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.path = self.directory / "results.token"
        self.path.write_text("1|synthetic")
        self.path.chmod(0o600)
        http = patch("result_metrics.HTTPConnection")
        self.conn = http.start().return_value
        self.addCleanup(http.stop)
        listener = patch("result_metrics.trusted_listener", return_value=True)
        self.trust = listener.start()
        self.addCleanup(listener.stop)
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def result(self, identity=17, **fields):
        self.response.read.return_value = json.dumps({"data": {"id": identity, "data": fields}}).encode()
        return enrich(ROW, self.directory)

    def test_scoped_fields_and_zero_loss(self):
        row = self.result(ping={"jitter": 0.278}, packetLoss=0, interface={"ip": "private"})
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/api/v1/results/17"))
        self.assertEqual(row, ROW | {"jitter": 0.278, "packetLoss": 0})
        self.assertIn("0.278 ms", render(row)[1])
        self.assertIn("0 %", render(row)[1])

    def test_partial(self):
        row = self.result(ping={"jitter": False}, packetLoss=0.0001)
        self.assertNotIn("jitter", row)
        self.assertIn("&lt;0.001 %", render(row)[1])
        self.assertEqual(self.result(ping={"jitter": 0}, packetLoss=101), ROW | {"jitter": 0})

    def test_wrong_result(self):
        self.assertEqual(self.result(identity=18, packetLoss=12), ROW)

    def test_unavailable(self):
        self.response.status = 403
        self.assertEqual(self.result(packetLoss=5), ROW)
        self.response.status = 200
        self.response.read.side_effect = TimeoutError()
        self.assertEqual(enrich(ROW, self.directory), ROW)

    def test_no_authorization_to_untrusted_listener(self):
        self.trust.return_value = False
        self.assertEqual(self.result(packetLoss=5), ROW)
        self.conn.request.assert_not_called()

    def test_permissions_and_missing_token(self):
        self.path.chmod(0o644)
        self.assertEqual(self.result(packetLoss=5), ROW)
        self.path.unlink()
        self.assertEqual(self.result(packetLoss=5), ROW)
        self.conn.connect.assert_not_called()
