import tempfile
import unittest
from unittest.mock import patch, Mock
from pathlib import Path
import lcc


def msg(text="/ping", uid=42, kind="private"):
    return {"text": text, "chat": {"type": kind, "id": uid},
            "from": {"id": uid, "is_bot": False}}


class BotTests(unittest.TestCase):
    def test_owner(self):
        self.assertIn("Pong", lcc.reply(msg(), 42))
        self.assertIn("0.2.0", lcc.reply(msg("/status"), 42))

    def test_ignore(self):
        for m in [msg(uid=43), msg(kind="group"), msg(kind="supergroup"),
                  {}, msg("/ping extra"), msg("/pair"), msg("/stop"),
                  dict(msg(), chat={"type": "private", "id": 99}),
                  dict(msg(), **{"from": {"id": 42, "is_bot": True}})]:
            self.assertIsNone(lcc.reply(m, 42))

    @patch("lcc.time.sleep")
    def test_retry_and_offset(self, sleep):
        api = Mock()
        api.call.side_effect = [OSError(), [{"update_id": 7, "message": msg()}],
                                [{"update_id": 8, "message": msg("/status")}]]
        stream = lcc.updates(api)
        self.assertEqual(next(stream), msg())
        self.assertEqual(next(stream), msg("/status"))
        self.assertEqual(api.call.call_args.kwargs["offset"], 8)
        sleep.assert_called_once_with(2)

    def test_pairing(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "config/.env"
            with (patch.object(lcc, "CONFIG", file),
                  patch("lcc.getpass.getpass", return_value="1:fake"),
                  patch("lcc.secrets.token_hex", return_value="abc"),
                  patch("lcc.Telegram.call", side_effect=[{"username":"example"}, {"url":""}]),
                  patch("lcc.updates", return_value=[msg("/pair wrong", 12),
                        msg("/pair abc", 13, "group"), msg("/pair abc")])):
                self.assertEqual(lcc.setup(), 0)
                self.assertIn("OWNER_ID=42", file.read_text())
                self.assertEqual(file.stat().st_mode & 0o777, 0o600)
                self.assertEqual(lcc.setup(), 1)
