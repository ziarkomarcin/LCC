import unittest
from unittest.mock import Mock, patch

import panel
from test_lcc import msg
from workspace import Workspace, local_status, probe, open_webui


class WorkspaceTests(unittest.TestCase):
    @patch("workspace.subprocess.run")
    @patch("workspace.Thread")
    def test_scoped_single_use(self, thread, run):
        state = Workspace()
        token = state.confirm()
        state.start("ai:go:invalid")
        state.start(token)
        run.assert_not_called()
        token = state.confirm()
        state.start(token)
        state.start(token)
        state.start(state.confirm())
        thread.assert_called_once_with(target=open_webui, args=(state.cancel_browser,), daemon=True)
        thread.return_value.start.assert_called_once()
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-3:], ["start", "open-terminal.service", "open-webui.service"])

    @patch("workspace.subprocess.run")
    def test_expired(self, run):
        state = Workspace()
        with patch("workspace.time.time", return_value=1):
            token = state.confirm()
        state.start(token)
        run.assert_not_called()

    @patch("workspace.HTTPSConnection")
    def test_no_credentials(self, https):
        conn = https.return_value
        conn.getresponse.return_value.status = 401
        self.assertIn("odpowiada", probe())
        conn.request.assert_called_once_with("GET", "/v1/models")
        conn.request.side_effect = OSError()
        self.assertIn("brak odpowiedzi", probe())

    @patch("workspace.HTTPConnection")
    @patch("workspace.subprocess.run")
    def test_health(self, run, http):
        run.side_effect = [Mock(stdout="inactive"), Mock(stdout="active")]
        http.return_value.request.side_effect = ConnectionRefusedError()
        text = local_status()
        self.assertIn("wyłączony", text)
        self.assertIn("brak potwierdzenia", text)
        http.return_value.request.assert_called_once_with("GET", "/health")

    @patch("panel.workspace")
    def test_stale_and_forged_callbacks(self, workspace):
        reports = Mock()
        reports.center.matches.return_value = reports.ai.matches.return_value = False
        q = {"from": msg()["from"], "message": msg(), "id": "test", "data": "ai:go:test"}
        panel.callback(q, 42, reports)
        reports.ai.matches.return_value = True
        panel.callback(q | {"from": msg(uid=5)["from"]}, 42, reports)
        panel.callback(q | {"message": msg(kind="group")}, 42, reports)
        workspace.start.assert_not_called()

    @patch("workspace.time.sleep")
    @patch("workspace.healthy", side_effect=[ConnectionRefusedError(), False, True])
    @patch("workspace.subprocess.run")
    def test_firefox_after_readiness(self, run, healthy, sleep):
        self.assertTrue(open_webui())
        self.assertEqual(healthy.call_count, 3)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-3:], [
            "/usr/bin/firefox", "--new-tab", "http://127.0.0.1:8080/"])

    @patch("workspace.time.monotonic", side_effect=[0, 61])
    @patch("workspace.subprocess.run")
    def test_timeout_does_not_open_browser(self, run, clock):
        self.assertFalse(open_webui())
        run.assert_not_called()

    @patch("workspace.Thread")
    @patch("workspace.subprocess.run", side_effect=OSError())
    def test_start_failure(self, run, thread):
        state = Workspace()
        state.start(state.confirm())
        thread.assert_not_called()

    @patch("workspace.subprocess.run")
    def test_confirmed_stop_only(self, run):
        state = Workspace()
        state.stop(state.confirm())
        state.start(state.confirm(stop=True))
        run.assert_not_called()
        token = state.confirm(stop=True)
        state.stop(token)
        state.stop(token)
        state.stop(state.confirm(stop=True))
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ["/usr/bin/systemctl", "--user", "--no-ask-password",
                                                "--no-block", "stop", "open-webui.service", "open-terminal.service"])
        self.assertFalse(open_webui(state.cancel_browser))

    @patch("workspace.subprocess.run")
    def test_cancelled_and_expired_stop(self, run):
        state = Workspace()
        with patch("workspace.time.time", return_value=1):
            token = state.confirm(stop=True)
        state.stop(token)
        reports = Mock()
        query = {"from": msg()["from"], "message": msg(), "id": "test", "data": "ai:stop"}
        with patch.object(panel, "workspace", state):
            panel.callback(query, 42, reports)
            reports.ai.ai_view.assert_called_once_with(confirm="ai:stop")
            token = state.confirm(stop=True)
            panel.callback(query | {"data": "ai:show"}, 42, reports)
            panel.callback(query | {"data": token}, 42, reports)
        run.assert_not_called()
