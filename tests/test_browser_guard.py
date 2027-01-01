"""Unit tests for fail-closed browser daemon & non-Gemini tab origin guards."""

from __future__ import annotations

import argparse
import fcntl
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from gemini_fleet import browser
from gemini_fleet.panel import controller


class BrowserOriginGuardTests(unittest.TestCase):
    def test_consumer_task_mutation_is_not_replayed_on_http_failure(self) -> None:
        from gemini_fleet.js_snippets import GQL_HELPER_JS
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        script = r"""
global.crypto = require('crypto').webcrypto;
global.location = {origin: 'https://gemini.google.com', pathname: '/u/0/app'};
global.window = {__zedGqlXsrf: {0: {tok: 'synthetic', ts: Date.now()}}, WIZ_global_data: {}};
global.sessionStorage = {getItem: () => null, setItem: () => {}};
let calls = 0;
global.fetch = async () => { calls++; return {type: 'basic', status: 403, ok: false}; };
const fn = new Function(process.env.FLEET_HELPER + `\nreturn gqlSendTaskTurn;`)();
fn({acct:0,text:'test',model:'auto',effort:'low'}).then(r => process.stdout.write(JSON.stringify({calls,r})));
"""
        result = subprocess.run(["node", "-e", script], env={**os.environ, "FLEET_HELPER": GQL_HELPER_JS},
                                capture_output=True, text=True, check=True)
        out = json.loads(result.stdout)
        self.assertEqual(out["calls"], 1)
        self.assertEqual(out["r"]["status"], 403)
        self.assertFalse(out["r"]["ok"])

    def test_consumer_helpers_refuse_wrong_surface_before_network(self) -> None:
        from gemini_fleet.js_snippets import ACCOUNT_CTX_HELPER_JS, GQL_HELPER_JS, SCOTTY_UPLOAD_HELPER_JS
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        script = """
global.location = {origin: 'https://enterprise.gemini.google.com', pathname: '/cid/test'};
global.fetch = () => { throw new Error('network should not run'); };
try { new Function(process.env.FLEET_HELPER)(); process.exit(2); }
catch (e) { if (e.message !== 'consumer_surface_required') process.exit(3); }
"""
        for helper in (GQL_HELPER_JS, ACCOUNT_CTX_HELPER_JS, SCOTTY_UPLOAD_HELPER_JS):
            with self.subTest(helper=helper[:50]):
                subprocess.run(["node", "-e", script], env={**os.environ, "FLEET_HELPER": helper},
                               capture_output=True, text=True, check=True)

    def test_ab_eval_reports_ambiguous_empty_or_invalid_output_without_retry(self) -> None:
        with mock.patch.object(browser, "assert_session_daemon_alive"), \
             mock.patch.object(browser, "read_session_target", return_value=None):
            for output in ("", "warning: invalid output"):
                with self.subTest(output=output), \
                     mock.patch.object(browser.subprocess, "check_output", return_value=output) as call:
                    with self.assertRaisesRegex(RuntimeError, "execution outcome is unknown"):
                        browser.ab_eval("1+1")
                    self.assertEqual(call.call_count, 1)
                    self.assertEqual(call.call_args.kwargs["stderr"], browser.subprocess.PIPE)

    def test_ab_eval_unwraps_structured_json_and_rejects_failure(self) -> None:
        with mock.patch.object(browser, "assert_session_daemon_alive"), \
             mock.patch.object(browser, "read_session_target", return_value=None), \
             mock.patch.object(browser.subprocess, "check_output", return_value=json.dumps({"success": True, "data": {"result": '{"value":3}'}})) as call:
            self.assertEqual(browser.ab_eval("test"), {"value": 3})
            self.assertIn("--json", call.call_args.args[0])
        with mock.patch.object(browser, "assert_session_daemon_alive"), \
             mock.patch.object(browser, "read_session_target", return_value=None), \
             mock.patch.object(browser.subprocess, "check_output", return_value=json.dumps({"success": False, "data": {}})):
            with self.assertRaisesRegex(RuntimeError, "execution outcome is unknown"):
                browser.ab_eval("test")

    def _setup_live_session(self, tmp: Path, session: str, target_payload: dict | None = None) -> None:
        (tmp / f"{session}.pid").write_text(f"{os.getpid()}\n", encoding="utf-8")
        (tmp / f"{session}.sock").write_text("", encoding="utf-8")
        if target_payload is not None:
            (tmp / f"{session}.target").write_text(json.dumps(target_payload), encoding="utf-8")

    def test_ab_eval_fails_closed_when_daemon_detached(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(browser, "_session_runtime_dirs", return_value=[Path(td)]), \
                 mock.patch.object(browser.subprocess, "check_output") as m_out:
                with self.assertRaises(browser.BrowserSessionDetachedError):
                    browser.ab_eval("1+1", session="gemini-pool")
                m_out.assert_not_called()

    def test_ab_eval_rebinds_before_evaluating_when_target_is_non_gemini(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._setup_live_session(
                tmp,
                "gemini-pool",
                {"targetId": "T_GH", "url": "https://github.com/ZedPL/zedc", "pinned": False},
            )
            calls: list[str] = []

            def fake_ensure(session: str = browser.BROWSER_SESSION, *, open_if_missing: bool = False, pin: bool = True) -> str:
                calls.append(f"ensure:{session}:{open_if_missing}:{pin}")
                return "T_GEM"

            def fake_check_output(cmd, **kwargs):
                calls.append("eval")
                return '{"success":true,"data":{"result":"ok"}}'

            with mock.patch.object(browser, "_session_runtime_dirs", return_value=[tmp]), \
                 mock.patch.object(browser, "ensure_gemini_tab", side_effect=fake_ensure), \
                 mock.patch.object(browser.subprocess, "check_output", side_effect=fake_check_output):
                res = browser.ab_eval("location.href", session="gemini-pool")
            self.assertEqual(res, "ok")
            self.assertEqual(calls, ["ensure:gemini-pool:False:True", "eval"])

    def test_ab_eval_refuses_non_gemini_when_no_gemini_tab_exists(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._setup_live_session(
                tmp,
                "gemini-pool",
                {"targetId": "T_GH", "url": "https://github.com/ZedPL/zedc", "pinned": False},
            )
            with mock.patch.object(browser, "_session_runtime_dirs", return_value=[tmp]), \
                 mock.patch.object(browser, "find_hub_tab_target", return_value=None), \
                 mock.patch.object(browser.subprocess, "check_output") as m_eval:
                with self.assertRaises(browser.BrowserWrongOriginError):
                    browser.ab_eval("location.href", session="gemini-pool")
                m_eval.assert_not_called()

    def test_find_hub_tab_target_ranks_panel_live_app_and_chat_skips_sorry(self) -> None:
        tabs = [
            {"targetId": "T_SORRY", "url": "https://gemini.google.com/sorry/index", "title": "Sorry"},
            {"targetId": "T_CHAT", "url": "https://gemini.google.com/app/abcdef123", "title": "Chat"},
            {"targetId": "T_GH", "url": "https://github.com/ZedPL/zedc", "title": "GitHub"},
        ]
        with mock.patch.object(browser, "ab_tab_list", return_value=tabs):
            self.assertEqual(browser.find_hub_tab_target("gemini-pool"), "T_CHAT")

        tabs.append({"id": "T_U0", "url": "https://gemini.google.com/u/0/app", "title": "Gemini"})
        with mock.patch.object(browser, "ab_tab_list", return_value=tabs):
            self.assertEqual(browser.find_hub_tab_target("gemini-pool"), "T_U0")

        tabs.append({"targetId": "T_LIVE", "url": "https://gemini.google.com/app/1", "title": "Live", "keep": "live"})
        with mock.patch.object(browser, "ab_tab_list", return_value=tabs):
            self.assertEqual(browser.find_hub_tab_target("gemini-pool"), "T_LIVE")

        tabs.append({"targetId": "T_PANEL", "url": "https://gemini.google.com/u/0/app", "title": "Gemini Fleet Control Panel"})
        with mock.patch.object(browser, "ab_tab_list", return_value=tabs):
            self.assertEqual(browser.find_hub_tab_target("gemini-pool"), "T_PANEL")

    def test_ensure_gemini_tab_fast_path_zero_cdp_when_already_pinned(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._setup_live_session(
                tmp,
                "gemini-pool",
                {"targetId": "T_PIN", "url": "https://gemini.google.com/u/0/app", "pinned": True},
            )
            with mock.patch.object(browser, "_session_runtime_dirs", return_value=[tmp]), \
                 mock.patch.object(browser, "ab_tab_list") as m_list, \
                 mock.patch.object(browser, "ab_tab_pin") as m_pin:
                tid = browser.ensure_gemini_tab("gemini-pool", open_if_missing=True, pin=True)
            self.assertEqual(tid, "T_PIN")
            m_list.assert_not_called()
            m_pin.assert_not_called()

    def test_sync_resources_skips_off_origin_and_overlapping_lock(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            state_dir = tmp / "state"
            rt_dir = tmp / "rt"
            rt_dir.mkdir()
            self._setup_live_session(
                rt_dir,
                "gemini-pool",
                {"targetId": "T_GH", "url": "https://github.com/ZedPL/zedc", "pinned": False},
            )
            args = argparse.Namespace(session="gemini-pool", refresh=False)

            # 1. Off-origin target skips cleanly with rc=0 and zero ab_eval calls.
            buf = io.StringIO()
            with mock.patch.object(controller, "STATE_DIR", state_dir), \
                 mock.patch.object(browser, "_session_runtime_dirs", return_value=[rt_dir]), \
                 mock.patch.object(controller, "collect_seed_resources", return_value={"ok": True}), \
                 mock.patch.object(controller, "ab_eval") as m_eval, \
                 redirect_stdout(buf):
                rc = controller.cmd_sync_resources(args)
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["skipped"], "non_gemini_target")
            m_eval.assert_not_called()

            # 2. Overlapping lock skips immediately without waiting.
            lock_f = (state_dir / "sync_resources.lock").open("a+")
            try:
                fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                buf2 = io.StringIO()
                with mock.patch.object(controller, "STATE_DIR", state_dir), \
                     mock.patch.object(controller, "collect_seed_resources") as m_collect, \
                     redirect_stdout(buf2):
                    rc2 = controller.cmd_sync_resources(args)
                self.assertEqual(rc2, 0)
                self.assertEqual(json.loads(buf2.getvalue())["skipped"], "sync_already_in_flight")
                m_collect.assert_not_called()
            finally:
                fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)
                lock_f.close()


if __name__ == "__main__":
    unittest.main()
