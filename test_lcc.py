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
        self.assertIn("0.3.1-preview", lcc.reply(msg("/status"), 42))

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

    def test_idle_pairing_expiry(self):
        api = Mock()
        api.call.return_value = []
        with patch("lcc.pairing_clock", side_effect=[98, 100]):
            with self.assertRaisesRegex(SystemExit, "expired"):
                next(lcc.updates(api, deadline=100))
        self.assertEqual(api.call.call_args.kwargs["timeout"], 2)

    def test_pairing_retry_budget(self):
        api = Mock()
        api.call.side_effect = OSError()
        with (patch("lcc.pairing_clock", side_effect=[98, 99, 100]),
              patch("lcc.time.sleep") as sleep):
            with self.assertRaisesRegex(SystemExit, "expired"):
                next(lcc.updates(api, deadline=100))
        sleep.assert_called_once_with(1)

    def test_no_visible_token_fallback(self):
        import warnings

        def unsafe_prompt(prompt):
            warnings.warn("Cannot hide input", lcc.getpass.GetPassWarning)
            self.fail("Input must stop before reading the token")

        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(lcc, "CONFIG", Path(tmp) / ".env"),
              patch("lcc.getpass.getpass", unsafe_prompt)):
            with self.assertRaisesRegex(SystemExit, "Hidden input"):
                lcc.setup()
