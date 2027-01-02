"""Offline tests for the Gemini Enterprise surface adapter.

These tests never attach to Chrome and never call a widget RPC. The synthetic
config id below is not an organization id.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gemini_fleet import browser
from gemini_fleet.backend import dispatch as disp
from gemini_fleet.backend import rpc
from gemini_fleet.backend import watcher
from gemini_fleet.enterprise import _scrub, enterprise_quota, public_detect
from gemini_fleet.surfaces import (
    hub_rank,
    is_allowed_origin,
    is_fleet_url,
    item_surface,
    parse_fleet_url,
    prefer_state_key,
    state_key,
    worker_url,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SYN_CID = "00000000-0000-4000-8000-000000000001"
_KEY_RE = re.compile(r"AIza[0-9A-Za-z_\-]{10,}")
_SOURCE_FILES = (
    "panel/src/15_enterprise.js",
    "gemini_fleet/enterprise.py",
    "gemini_fleet/surfaces.py",
    "docs/enterprise.md",
    "scripts/connect-wsl-chrome.sh",
    "gemini_fleet_panel.js",
)


def _node_enterprise(cookie: str, body: str) -> dict:
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node is not installed")
    source = (REPO_ROOT / "panel" / "src" / "15_enterprise.js").read_text(encoding="utf-8")
    function_body = source + "\n; return ZF_ENTERPRISE;"
    script = """
const nodeCrypto = require('crypto');
global.crypto = nodeCrypto.webcrypto;
globalThis.__ZF_DEBUG_AUTH = true;
global.document = { cookie: process.env.ZF_COOKIE || '' };
global.location = {
  origin: 'https://enterprise.gemini.google.com',
  pathname: '/cid/' + process.env.ZF_CID,
};
global.window = {};
const api = new Function(process.env.ZF_FN)();
(async () => {
""" + body + """
})().then((out) => {
  process.stdout.write(JSON.stringify(out));
}).catch((err) => {
  console.error(err && err.stack ? err.stack : err);
  process.exit(1);
});
"""
    env = os.environ.copy()
    env["ZF_COOKIE"] = cookie
    env["ZF_CID"] = SYN_CID
    env["ZF_FN"] = function_body
    proc = subprocess.run(
        [node, "-e", script],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stderr or proc.stdout)
    return json.loads(proc.stdout)


def _sapisid_part(label: str, cookie: str, ts: int, origin: str) -> str:
    digest = hashlib.sha1(f"{ts} {cookie} {origin}".encode()).hexdigest()
    return f"{label} {ts}_{digest}"


class SurfaceRoutingTests(unittest.TestCase):
    def test_enterprise_operation_rejects_wrong_account_and_surface_before_rpc(self) -> None:
        from gemini_fleet.enterprise import invoke

        def run_in_page(js: str, **_kwargs: object) -> str:
            script = """
global.location = JSON.parse(process.env.TEST_LOCATION);
global.fetch = () => { throw new Error('unexpected remote call'); };
(async () => { process.stdout.write(await eval(process.env.TEST_JS)); })()
  .catch(e => { console.error(e); process.exit(1); });
"""
            for location in (
                {"origin": "https://enterprise.gemini.google.com", "pathname": f"/u/1/cid/{SYN_CID}"},
                {"origin": "https://gemini.google.com", "pathname": f"/cid/{SYN_CID}"},
                {"origin": "https://enterprise.gemini.google.com", "pathname": "/app"},
            ):
                env = dict(os.environ, TEST_JS=js, TEST_LOCATION=json.dumps(location))
                result = subprocess.run(["node", "-e", script], env=env, capture_output=True, text=True, check=True)
                self.assertEqual(json.loads(result.stdout)["error"], "enterprise_account_or_surface_mismatch")
            return json.dumps({"ok": False, "error": "enterprise_account_or_surface_mismatch"})

        with mock.patch("gemini_fleet.enterprise.ab_eval", side_effect=run_in_page):
            self.assertFalse(invoke("createTask", {"prompt": "test"}, expected_acct=0)["ok"])

    def test_failed_followup_is_not_replayed_without_parent(self) -> None:
        out = _node_enterprise("SAPISID=synthetic", """
  window.WIZ_global_data = {mUhl2b: 'AIzaSyntheticTestKey1234567890123',
    GuDyCc: JSON.stringify({fpaHost: 'https://attacker.example'})};
  const calls = [];
  global.fetch = async (url, opts) => {
    calls.push({url, body: JSON.parse(opts.body)});
    return {ok: false, status: 400, text: async () => JSON.stringify({error: {message: 'parent invalid'}})};
  };
  const result = await api.createTask({agentId: 'agent', parentTaskId: '42', prompt: 'test'});
  return {calls, result};
""")
        self.assertFalse(out["result"]["ok"])
        self.assertEqual(len(out["calls"]), 1)
        self.assertEqual(out["calls"][0]["body"]["task"]["parentTaskId"], "42")
        self.assertTrue(out["calls"][0]["url"].startswith("https://discoveryengine.clients6.google.com/"))

    def test_rejects_origin_spoofing_and_url_metadata(self) -> None:
        for url in (
            "https://gemini.google.com.attacker.example/app",
            "https://gemini.google.com@attacker.example/app",
            "https://gemini.google.com:444/app",
            "http://gemini.google.com/app",
            "https://enterprise.gemini.google.com.evil.example/cid/" + SYN_CID,
        ):
            with self.subTest(url=url):
                self.assertFalse(is_fleet_url(url))
        info = parse_fleet_url("https://gemini.google.com/app?next=/u/2/app/deadbeef")
        self.assertIsNone(info.acct)
        self.assertIsNone(info.task_id)

    def test_parse_enterprise_and_consumer_urls(self) -> None:
        ent = (
            "https://enterprise.gemini.google.com/u/2/cid/"
            f"{SYN_CID}/sessions/1234567?authuser=2"
        )
        info = parse_fleet_url(ent)
        self.assertEqual(info.surface, "enterprise")
        self.assertEqual(info.acct, 2)
        self.assertEqual(info.cid, SYN_CID)
        self.assertEqual(info.task_id, "1234567")
        self.assertFalse(info.sorry)
        self.assertTrue(is_fleet_url(ent))

        workforce = f"https://enterprise.gemini.cloud.google/cid/{SYN_CID}"
        cloud = parse_fleet_url(workforce)
        self.assertEqual(cloud.surface, "enterprise")
        self.assertEqual(cloud.acct, 0)
        self.assertIsNone(cloud.task_id)
        self.assertTrue(is_allowed_origin(cloud.origin))

        consumer = parse_fleet_url("https://gemini.google.com/u/3/app/abc123")
        self.assertEqual(consumer.surface, "consumer")
        self.assertEqual(consumer.acct, 3)
        self.assertEqual(consumer.task_id, "abc123")
        self.assertIsNone(consumer.cid)

        self.assertFalse(is_fleet_url("https://enterprise.gemini.google.com/sorry/index"))
        self.assertFalse(is_fleet_url("https://github.com/example/repo"))
        self.assertFalse(is_fleet_url("chrome://newtab"))
        self.assertFalse(is_allowed_origin("https://business.gemini.google"))

    def test_state_keys_do_not_collide_on_authuser_zero(self) -> None:
        self.assertEqual(state_key(0, "abc123"), "0:abc123")
        self.assertEqual(state_key(0, "c_abc123", "consumer"), "0:abc123")
        self.assertEqual(state_key(0, "123456", "enterprise"), "ent:0:123456")
        convs = {"ent:0:123456": {"kind": "LIVE"}}
        self.assertEqual(prefer_state_key(convs, 0, "123456"), "ent:0:123456")
        convs["0:123456"] = {"kind": "LIVE"}
        self.assertEqual(prefer_state_key(convs, 0, "123456"), "0:123456")
        self.assertEqual(item_surface({"convId": "abc123"}, "enterprise"), "consumer")
        self.assertEqual(item_surface({"convId": "123456"}, "enterprise"), "enterprise")
        self.assertEqual(item_surface({"convId": "123456", "surface": "consumer"}, "enterprise"), "consumer")
        self.assertEqual(item_surface({}, "enterprise"), "enterprise")
        self.assertEqual(item_surface({"convId": "123456"}, "consumer"), "consumer")
        self.assertEqual(
            worker_url("enterprise", 0, "123456", SYN_CID),
            f"https://enterprise.gemini.google.com/cid/{SYN_CID}/sessions/123456",
        )
        self.assertEqual(
            worker_url("enterprise", 0, "123456", None),
            "https://enterprise.gemini.google.com/sessions/123456",
        )
        self.assertEqual(
            worker_url("consumer", 3, "abc123"),
            "https://gemini.google.com/u/3/app/abc123",
        )

    def test_hub_rank_prefers_the_attached_surface_on_a_tie(self) -> None:
        ent = f"https://enterprise.gemini.google.com/cid/{SYN_CID}"
        task = f"https://enterprise.gemini.google.com/cid/{SYN_CID}/sessions/123456"
        self.assertEqual(hub_rank("https://github.com/example/repo"), 0)
        self.assertEqual(hub_rank("https://gemini.google.com/sorry/index"), 0)
        self.assertEqual(hub_rank("https://enterprise.gemini.google.com/sorry/index"), 0)
        self.assertEqual(hub_rank("https://gemini.google.com/app/abc123"), 1)
        self.assertEqual(hub_rank("https://gemini.google.com/u/0/app"), 2)
        self.assertEqual(hub_rank(task), 1)
        self.assertEqual(hub_rank(ent), 2)
        self.assertEqual(hub_rank(ent, title="Gemini Fleet Control Panel"), 4)
        self.assertEqual(hub_rank(task, keep="live"), 3)

        tabs = [
            {"targetId": "T_CON", "url": "https://gemini.google.com/u/0/app", "title": "Gemini"},
            {"targetId": "T_ENT", "url": ent, "title": "Enterprise"},
            {"targetId": "T_SORRY", "url": "https://enterprise.gemini.google.com/sorry/index", "title": "Sorry"},
            {"targetId": "T_GH", "url": "https://github.com/example/repo", "title": "GitHub"},
        ]
        with mock.patch.object(browser, "ab_tab_list", return_value=tabs), \
             mock.patch.object(browser, "read_session_target", return_value={"url": ent}):
            self.assertEqual(browser.find_hub_tab_target("gemini-pool"), "T_ENT")
        with mock.patch.object(browser, "ab_tab_list", return_value=tabs), \
             mock.patch.object(browser, "read_session_target", return_value={"url": "https://gemini.google.com/u/0/app"}):
            self.assertEqual(browser.find_hub_tab_target("gemini-pool"), "T_CON")

    def test_pinned_enterprise_tab_does_not_open_a_consumer_hub(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            session = "gemini-pool"
            (tmp / f"{session}.pid").write_text(f"{os.getpid()}\n", encoding="utf-8")
            (tmp / f"{session}.sock").write_text("", encoding="utf-8")
            (tmp / f"{session}.target").write_text(json.dumps({
                "targetId": "T_ENT",
                "url": f"https://enterprise.gemini.google.com/cid/{SYN_CID}",
                "pinned": True,
            }), encoding="utf-8")
            with mock.patch.object(browser, "_session_runtime_dirs", return_value=[tmp]), \
                 mock.patch.object(browser, "ab_tab_list") as listed, \
                 mock.patch.object(browser.subprocess, "check_call") as opened:
                tid = browser.ensure_gemini_tab(session, open_if_missing=True, pin=True)
            self.assertEqual(tid, "T_ENT")
            listed.assert_not_called()
            opened.assert_not_called()

    def test_sorry_and_unrelated_tabs_stay_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            session = "gemini-pool"
            (tmp / f"{session}.pid").write_text(f"{os.getpid()}\n", encoding="utf-8")
            (tmp / f"{session}.sock").write_text("", encoding="utf-8")
            (tmp / f"{session}.target").write_text(json.dumps({
                "targetId": "T_SORRY",
                "url": "https://enterprise.gemini.google.com/sorry/index",
                "pinned": True,
            }), encoding="utf-8")
            with mock.patch.object(browser, "_session_runtime_dirs", return_value=[tmp]), \
                 mock.patch.object(browser, "ab_tab_list", return_value=[]):
                with self.assertRaises(browser.BrowserWrongOriginError):
                    browser.ensure_gemini_tab(session, open_if_missing=False, pin=True)
        for token in ("tab_gone", "No target", "tab not found", "detached target", "Target closed"):
            self.assertIn(token, browser._TAB_RECOVERY_TOKENS)


class EnterpriseClientTests(unittest.TestCase):
    def test_consumer_detection_does_not_report_enterprise_models(self) -> None:
        out = _node_enterprise("", """
  location.origin = 'https://gemini.google.com';
  location.pathname = '/u/1/app';
  return api.detect();
""")
        self.assertTrue(out["ok"])
        self.assertEqual(out["surface"], "consumer")
        self.assertEqual(out["modelNames"], [])
        self.assertFalse(out["modelsVerified"])

    def test_watcher_cannot_automatically_approve_enterprise_task(self) -> None:
        with mock.patch("gemini_fleet.identities.IDENTITIES_FILE") as registry, \
             mock.patch("gemini_fleet.enterprise.current_surface", return_value="enterprise"), \
             mock.patch("gemini_fleet.enterprise.resume_task") as resume, \
             mock.patch.object(disp, "check_hub_and_sorry_gate", return_value={"ok": True}):
            registry.exists.return_value = False
            result = disp.backend_approve_batch([{"name": "w", "acct": 0, "convId": "1234", "surface": "enterprise"}], actor="watcher")
        resume.assert_not_called()
        self.assertEqual(result[0]["error"], "enterprise_approval_requires_explicit_action")

    def test_authorization_hash_uses_page_origin_and_fake_cookies(self) -> None:
        ts = 1700000000
        origin = "https://enterprise.gemini.google.com"
        primary = "SAPISID=fake-sap; __Secure-1PAPISID=fake-1p; __Secure-3PAPISID=fake-3p"
        body = """
  const ts = 1700000000;
  const header = await api.debugAuthorization(ts);
  document.cookie = '__Secure-3PAPISID=only3p';
  const fallback = await api.debugAuthorization(ts);
  const payload = api.buildTaskPayload({
    prompt: 'Reply with the single word pong.',
    title: 'pong',
    model: '4 Neon',
    effort: 'high',
    approvalMode: 'AUTO',
    parentTaskId: '42',
  });
  const ask = api.buildTaskPayload({ prompt: 'x', model: 'auto', approvalMode: 'APPROVAL_MODE_ASK' });
  const working = api.mapTask({ id: '9001', state: 'WORKING', title: 'pong', agentId: 'rcd9mm0u-1', updateTime: 't' });
  const failed = api.mapTask({ id: '9002', state: 'FAILED', title: 'x', stateDetail: { reason: 'QUOTA_EXHAUSTED' } });
  const approval = api.mapTask({ id: '9003', state: 'REQUIRES_ACTION', title: 'y' });
  const done = api.mapTask({ id: '9004', state: 'COMPLETED', title: 'z' });
  return { header, fallback, payload, ask, working, failed, approval, done };
"""
        out = _node_enterprise(primary, body)
        expected = " ".join([
            _sapisid_part("SAPISIDHASH", "fake-sap", ts, origin),
            _sapisid_part("SAPISID1PHASH", "fake-1p", ts, origin),
            _sapisid_part("SAPISID3PHASH", "fake-3p", ts, origin),
        ])
        self.assertEqual(out["header"], expected)
        self.assertEqual(
            out["fallback"],
            " ".join([
                _sapisid_part("SAPISIDHASH", "only3p", ts, origin),
                _sapisid_part("SAPISID3PHASH", "only3p", ts, origin),
            ]),
        )
        spec = out["payload"]["spec"]
        self.assertEqual(spec["inputs"][0]["content"]["role"], "user")
        self.assertEqual(spec["inputs"][0]["content"]["content"][0]["text"], "Reply with the single word pong.")
        self.assertEqual(spec["modelConfig"]["modelSelectionMode"], "USER_SELECTED")
        self.assertEqual(spec["modelConfig"]["model"], "publishers/google/models/gemini-4-neon")
        self.assertNotIn("effortLevel", spec["modelConfig"])
        self.assertEqual(spec["hitlConfig"]["approvalMode"], "AUTO")
        self.assertEqual(out["ask"]["spec"]["hitlConfig"]["approvalMode"], "ASK")
        self.assertEqual(out["ask"]["spec"]["modelConfig"]["modelSelectionMode"], "AUTO")
        self.assertNotIn("model", out["ask"]["spec"]["modelConfig"])
        self.assertEqual(out["payload"]["labels"]["goog-task-origin"], "gemini-fleet")
        self.assertEqual(out["payload"]["parentTaskId"], "42")
        self.assertEqual(out["working"]["panelKind"], "WORKING")
        self.assertEqual(out["working"]["candState"], [1])
        self.assertEqual(out["working"]["stepCount"], 1)
        self.assertFalse(out["working"]["isFailedTurn"])
        self.assertEqual(out["failed"]["panelKind"], "ERROR")
        self.assertFalse(out["failed"]["isFailedTurn"])
        self.assertEqual(out["failed"]["reason"], "QUOTA_EXHAUSTED")
        self.assertEqual(out["approval"]["panelKind"], "APPROVAL")
        self.assertTrue(out["approval"]["hasApprovalCard"])
        self.assertEqual(out["done"]["panelKind"], "IDLE")
        self.assertEqual(out["done"]["candState"], [2])

    def test_sources_do_not_embed_keys_or_the_synthetic_cid(self) -> None:
        for rel in _SOURCE_FILES:
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertIsNone(_KEY_RE.search(text), rel)
            self.assertNotIn(SYN_CID, text, rel)
            self.assertNotIn("172.30.192.1", text, rel)
        script = REPO_ROOT / "scripts" / "connect-wsl-chrome.sh"
        self.assertTrue(os.access(script, os.X_OK))
        bundle = (REPO_ROOT / "gemini_fleet_panel.js").read_text(encoding="utf-8")
        self.assertIn("scanEnterpriseQuota", bundle)
        self.assertIn("zf-plan-enterprise", bundle)
        self.assertIn("Enterprise · server-enforced quota", bundle)
        self.assertIn("ent:${Number(acct)}:${cid}", bundle)

    def test_scrub_drops_auth_material(self) -> None:
        cleaned = _scrub({
            "ok": True,
            "authorization": "SAPISIDHASH 1700000000_deadbeef",
            "apiKey": "AIzaFAKEKEYVALUE1234567890",
            "serverToken": "sekret",
            "configId": SYN_CID,
            "note": "prefix AIzaFAKEKEYVALUE1234567890 suffix",
        })
        dumped = json.dumps(cleaned)
        self.assertEqual(cleaned, {"ok": True, "note": "prefix [redacted] suffix"})
        self.assertNotIn("SAPISIDHASH", dumped)
        self.assertNotIn("AIza", dumped)
        self.assertNotIn(SYN_CID, dumped)

    def test_public_detect_drops_org_fields(self) -> None:
        with mock.patch("gemini_fleet.enterprise.invoke", return_value={
            "ok": True,
            "surface": "enterprise",
            "authuser": 0,
            "email": "person@example.com",
            "cid": SYN_CID,
            "models": ["Gemini Neon"],
        }):
            data = public_detect()
        self.assertEqual(data["surface"], "enterprise")
        self.assertNotIn("email", data)
        self.assertNotIn("cid", data)
        self.assertEqual(data["models"], ["Gemini Neon"])

    def test_enterprise_quota_does_not_emit_consumer_usage_query(self) -> None:
        captured: list[str] = []

        def fake_eval(js: str, timeout: int = 60, use_stdin: bool = False, retries: int = 2) -> dict:
            self.assertEqual(retries, 0)
            captured.append(js)
            return {
                "ok": True,
                "surface": "enterprise",
                "authuser": 0,
                "reasons": ["QUOTA_EXHAUSTED"],
                "taskCounts": {"FAILED": 1},
                "taskCount": 1,
                "models": ["Gemini Neon"],
                "projectCount": 2,
                "email": "person@example.com",
                "cid": SYN_CID,
                "apiKey": "AIzaFAKEKEYVALUE1234567890",
                "authorization": "SAPISIDHASH 1_deadbeef",
            }

        with mock.patch("gemini_fleet.enterprise.current_surface", return_value="enterprise"), \
             mock.patch("gemini_fleet.enterprise.ab_eval", side_effect=fake_eval):
            rows = rpc.backend_quota()
            other = enterprise_quota([3])
        self.assertEqual(len(captured), 2)
        self.assertNotIn("UsagePageRefetchQuery", captured[0])
        self.assertNotIn("seenFps", captured[0])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["planLabel"], "Enterprise")
        self.assertFalse(rows[0]["hasPools"])
        self.assertFalse(rows[0]["isDasher"])
        self.assertEqual(rows[0]["quotaMode"], "server-enforced")
        self.assertEqual(rows[0]["reasons"], ["QUOTA_EXHAUSTED"])
        dumped = json.dumps(rows)
        self.assertNotIn("person@example.com", dumped)
        self.assertNotIn(SYN_CID, dumped)
        self.assertNotIn("AIza", dumped)
        self.assertNotIn("SAPISID", dumped)
        self.assertEqual(other, [])

    def test_scan_keeps_hex_conversations_on_the_consumer_rpc(self) -> None:
        calls: list[str] = []

        def fake_invoke(method: str, arg: object = None, timeout: int = 45, expected_acct: int | None = None) -> dict:
            calls.append(method)
            self.assertEqual(expected_acct, 0)
            return {
                "ok": True,
                "mapped": {
                    "panelKind": "WORKING",
                    "candState": [1],
                    "stepCount": 1,
                    "state": "WORKING",
                    "respTail": "state=WORKING",
                    "agentId": "rcd9mm0u-1",
                },
            }

        def fake_eval(js: str, timeout: int = 60, **_kw: object) -> list[dict]:
            calls.append("eval")
            self.assertIn("hNvQHb", js)
            self.assertIn("abc123", js)
            self.assertNotIn("123456789", js)
            return [{"name": "hex", "acct": 0, "convId": "abc123", "status": 200, "stepCount": 1, "steps": []}]

        with mock.patch("gemini_fleet.identities.IDENTITIES_FILE") as registry, \
             mock.patch("gemini_fleet.enterprise.current_surface", return_value="enterprise"), \
             mock.patch("gemini_fleet.enterprise.invoke", side_effect=fake_invoke), \
             mock.patch.object(rpc, "check_hub_and_sorry_gate", return_value={"ok": True}), \
             mock.patch.object(rpc, "ab_eval", side_effect=fake_eval):
            registry.exists.return_value = False
            rows = rpc.backend_scan([
                {"name": "ent", "acct": 0, "convId": "123456789"},
                {"name": "hex", "acct": 0, "convId": "abc123"},
            ], spacing_ms=100)
        self.assertEqual(calls, ["getTask", "eval"])
        by_name = {row["name"]: row for row in rows}
        self.assertEqual(by_name["ent"]["surface"], "enterprise")
        self.assertEqual(by_name["hex"]["convId"], "abc123")

    def test_new_worker_skips_the_consumer_pacer(self) -> None:
        with mock.patch("gemini_fleet.identities.IDENTITIES_FILE") as registry, \
             mock.patch("gemini_fleet.enterprise.current_surface", return_value="enterprise"), \
             mock.patch("gemini_fleet.enterprise.enterprise_new_worker", return_value={"ok": True, "name": "w1", "convId": "99"}) as created, \
             mock.patch.object(disp, "check_hub_and_sorry_gate", return_value={"ok": True}), \
             mock.patch.object(disp, "load_sessions_raw", return_value=[]), \
             mock.patch.object(disp, "reserve_webui_launch_slot") as paced:
            registry.exists.return_value = False
            out = disp.backend_new_worker(0, "Reply with the single word pong.", name="w1")
            with self.assertRaises(RuntimeError) as ctx:
                disp.backend_new_worker(0, "hi", attachments=["notes.md"])
        self.assertTrue(out["ok"])
        self.assertEqual(created.call_count, 1)
        paced.assert_not_called()
        self.assertIn("ENTERPRISE_UPLOAD_UNSUPPORTED", str(ctx.exception))

    def test_consumer_new_worker_still_reserves_a_launch_slot(self) -> None:
        def stop_after_reserve(*_args: object, **_kwargs: object) -> None:
            raise RuntimeError("PACER_REACHED")

        with mock.patch("gemini_fleet.identities.IDENTITIES_FILE") as registry, \
             mock.patch("gemini_fleet.enterprise.current_surface", return_value="consumer"), \
             mock.patch.object(disp, "check_hub_and_sorry_gate", return_value={"ok": True}), \
             mock.patch.object(disp, "load_sessions_raw", return_value=[]), \
             mock.patch.object(disp, "reserve_webui_launch_slot", side_effect=stop_after_reserve) as paced:
            registry.exists.return_value = False
            with self.assertRaises(RuntimeError) as ctx:
                disp.backend_new_worker(0, "hello", name="w1")
        self.assertIn("PACER_REACHED", str(ctx.exception))
        paced.assert_called_once()

    def test_watcher_does_not_claim_success_without_enterprise_result(self) -> None:
        box: dict = {"convs": {}, "acked": {}}

        def load() -> dict:
            return box

        saved: dict = {}

        def save(st: dict) -> None:
            saved["st"] = st

        scan = [{
            "name": "w",
            "acct": 0,
            "convId": "123456",
            "surface": "enterprise",
            "state": "COMPLETED",
            "agentId": "rcd9mm0u-9",
            "candState": [2],
            "stepCount": 0,
            "respId": "t1",
            "respTail": "state=COMPLETED",
            "respLen": 16,
            "promptHead": "pong",
            "hasApprovalCard": False,
            "isFailedTurn": False,
        }]
        with mock.patch.object(watcher, "load_state", side_effect=load), \
             mock.patch.object(watcher, "save_state", side_effect=save), \
             mock.patch.object(watcher, "load_sessions_raw", return_value=[]):
            rows = watcher.classify_and_update_state(scan)
        self.assertEqual(rows[0]["kind"], "UNKNOWN")
        record = saved["st"]["convs"]["ent:0:123456"]
        self.assertEqual(record["kind"], "UNKNOWN")
        self.assertEqual(record["surface"], "enterprise")
        self.assertEqual(record["agentId"], "rcd9mm0u-9")
        self.assertNotIn("0:123456", saved["st"]["convs"])

        box["convs"].clear()
        scan[0]["state"] = "FAILED"
        scan[0]["respId"] = "t2"
        with mock.patch.object(watcher, "load_state", side_effect=load), \
             mock.patch.object(watcher, "save_state", side_effect=save), \
             mock.patch.object(watcher, "load_sessions_raw", return_value=[]):
            failed = watcher.classify_and_update_state(scan)
        self.assertEqual(failed[0]["kind"], "ERROR")
        self.assertEqual(saved["st"]["convs"]["ent:0:123456"]["errStreak"], 0)

        box["convs"].clear()
        scan[0]["state"] = "REQUIRES_ACTION"
        scan[0]["respId"] = "t3"
        scan[0]["hasApprovalCard"] = True
        with mock.patch.object(watcher, "load_state", side_effect=load), \
             mock.patch.object(watcher, "save_state", side_effect=save), \
             mock.patch.object(watcher, "load_sessions_raw", return_value=[]):
            waiting = watcher.classify_and_update_state(scan)
        self.assertEqual(waiting[0]["kind"], "DONE_APPROVAL")


class EnterpriseStreamingAndArtifactsTests(unittest.TestCase):
    def test_extract_stream_objects_handles_split_chunks_and_escapes(self) -> None:
        out = _node_enterprise("SAPISID=synthetic", r"""
  const raw = JSON.stringify([
    {events: [{seqNum: '1', stateChanged: {state: 'WORKING'}}]},
    {events: [{seqNum: '2', step: {content: {role: 'model', content: [{text: 'a } " b \\ c'}]}}}]},
  ]);
  const parts = [];
  let buf = '';
  for (let i = 0; i < raw.length; i += 7) {
    buf += raw.slice(i, i + 7);
    const res = api.extractStreamObjects(buf);
    parts.push(...res.objects);
    buf = res.rest;
    if (res.ended) return {count: parts.length, text: parts[1].events[0].step.content.content[0].text, ended: true};
  }
  return {count: parts.length, ended: false};
""")
        self.assertTrue(out["ended"])
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["text"], 'a } " b \\ c')

    def test_stream_task_excludes_filler_and_returns_lossless_long_text(self) -> None:
        out = _node_enterprise("SAPISID=synthetic", r"""
  window.WIZ_global_data = {mUhl2b: 'AIzaSyntheticTestKey1234567890123'};
  const longText = 'START_MARKER ' + 'X'.repeat(62000) + ' MID_MARKER ' + 'Y'.repeat(500) + ' END_MARKER';
  const frames = [
    JSON.stringify({events: [{seqNum: '1', stateChanged: {state: 'WORKING'}}]}),
    JSON.stringify({events: [{seqNum: '2', step: {content: {role: 'user', content: [{text: 'prompt'}]}}}]}),
    JSON.stringify({events: [{seqNum: '3', step: {content: {role: 'model', contentStatus: 'ESCALATION_FILLER', content: [{text: 'Checking...'}]}}}]}),
    JSON.stringify({events: [{seqNum: '4', step: {content: {role: 'model', content: [{text: longText.slice(0, 30000)}]}}, stepUsage: {promptTokenCount: '10'}}]}),
    JSON.stringify({events: [{seqNum: '5', step: {content: {role: 'model', content: [{text: longText.slice(30000)}]}}, stepUsage: {promptTokenCount: '100', candidatesTokenCount: '200', totalTokenCount: '300'}}]}),
    JSON.stringify({events: [{seqNum: '6', stateChanged: {state: 'IDLE'}}]}),
  ];
  const full = '[' + frames.join(',\r\n') + ']';
  const enc = new TextEncoder().encode(full);
  let pos = 0;
  global.fetch = async () => ({
    ok: true, status: 200, type: 'basic',
    body: {
      getReader() {
        return {
          async read() {
            if (pos >= enc.length) return {done: true, value: undefined};
            const slice = enc.slice(pos, pos + 4096);
            pos += slice.length;
            return {done: false, value: slice};
          },
          async cancel() {},
        };
      },
    },
  });
  return await api.streamTask({taskId: '123', agentId: 'ag-1', idleMs: 250, maxWaitMs: 3000});
""")
        self.assertTrue(out["ok"])
        self.assertEqual(out["completeness"], "COMPLETE")
        self.assertEqual(out["lastState"], "IDLE")
        self.assertNotIn("Checking...", out["text"])
        self.assertIn("START_MARKER", out["text"])
        self.assertIn("MID_MARKER", out["text"])
        self.assertIn("END_MARKER", out["text"])
        self.assertGreater(out["textLen"], 62500)
        self.assertEqual(out["tokenUsage"]["totalTokenCount"], 300)

    def test_stream_task_marks_partial_on_truncation(self) -> None:
        out = _node_enterprise("SAPISID=synthetic", r"""
  window.WIZ_global_data = {mUhl2b: 'AIzaSyntheticTestKey1234567890123'};
  const big = JSON.stringify({events: [{seqNum: '1', step: {content: {role: 'model', content: [{text: 'A'.repeat(70000)}]}}} ]});
  const enc = new TextEncoder().encode('[' + big);
  let sent = false;
  global.fetch = async () => ({
    ok: true, status: 200, type: 'basic',
    body: {
      getReader() {
        return {
          async read() {
            if (sent) return new Promise(() => {});
            sent = true;
            return {done: false, value: enc};
          },
          async cancel() {},
        };
      },
    },
  });
  return await api.streamTask({taskId: '123', agentId: 'ag-1', maxBytes: 65536, idleMs: 200, maxWaitMs: 1000});
""")
        self.assertTrue(out["ok"])
        self.assertTrue(out["truncated"])
        self.assertEqual(out["completeness"], "PARTIAL")

    def test_artifacts_reject_traversal_and_spoofed_aiplatform_host(self) -> None:
        out = _node_enterprise("SAPISID=synthetic", r"""
  window.WIZ_global_data = {
    mUhl2b: 'AIzaSyntheticTestKey1234567890123',
    GuDyCc: JSON.stringify({fpaHost: 'https://discoveryengine.clients6.google.com', aiplatformHost: 'https://attacker.example'}),
  };
  const urls = [];
  const dlHeaders = [];
  global.fetch = async (url, opts) => {
    urls.push(String(url));
    if (String(url).includes('lookupAppConfig')) {
      return {ok: true, status: 200, type: 'basic', json: async () => ({engine: 'projects/12345/locations/global/collections/default_collection/engines/e'})};
    }
    if (String(url).includes('/artifacts')) {
      return {ok: true, status: 200, type: 'basic', json: async () => ({workspaceArtifacts: [
        {taskArtifactFile: {path: '/workspace/deliverables', type: 'DIRECTORY'}},
        {taskArtifactFile: {path: '/workspace/deliverables/out.txt', type: 'FILE', sizeBytes: '5'}},
        {taskArtifactFile: {path: '/workspace/deliverables/run.sh', type: 'FILE', sizeBytes: '9'}},
      ]})};
    }
    dlHeaders.push((opts && opts.headers) || {});
    if (String(url).includes('run.sh')) {
      const b64 = Buffer.from('#!/bin/sh').toString('base64');
      return {ok: true, status: 200, type: 'basic', headers: {get: (k) => k === 'x-goog-safety-encoding' ? 'base64' : (k === 'content-type' ? 'text/x-sh' : '')}, text: async () => b64};
    }
    return {ok: true, status: 200, type: 'basic', headers: {get: (k) => k === 'content-type' ? 'text/plain' : ''}, arrayBuffer: async () => new TextEncoder().encode('hello').buffer};
  };
  const bad = await api.downloadArtifact({taskId: '123', agentId: 'ag-1', path: '/workspace/../etc/passwd'});
  const listed = await api.listArtifacts({taskId: '123', agentId: 'ag-1'});
  const dl = await api.downloadArtifact({taskId: '123', agentId: 'ag-1', path: '/workspace/deliverables/out.txt'});
  const dlB64 = await api.downloadArtifact({taskId: '123', agentId: 'ag-1', path: '/workspace/deliverables/run.sh'});
  return {urls, dlHeaders, bad, listed, dl, dlB64};
""")
        self.assertEqual(out["bad"]["error"], "invalid_artifact_path")
        self.assertTrue(out["listed"]["ok"])
        self.assertEqual([a["path"] for a in out["listed"]["artifacts"]], [
            "/workspace/deliverables/out.txt",
            "/workspace/deliverables/run.sh",
        ])
        self.assertTrue(out["dl"]["ok"])
        self.assertEqual(out["dl"]["bytes"], 5)
        self.assertEqual(out["dl"]["data"], "aGVsbG8=")
        self.assertTrue(out["dlB64"]["ok"])
        self.assertEqual(out["dlB64"]["bytes"], 9)
        self.assertEqual(out["dlB64"]["data"], "IyEvYmluL3No")
        for h in out["dlHeaders"]:
            self.assertEqual(h.get("X-Goog-Encode-Response-If-Executable"), "base64")
        for u in out["urls"]:
            self.assertNotIn("attacker.example", u)
        self.assertTrue(any(u.startswith("https://aiplatform.clients6.google.com/v1beta1/") for u in out["urls"]))

    def test_list_connectors_scrubs_project_paths_and_server_uris(self) -> None:
        out = _node_enterprise("SAPISID=synthetic", r"""
  window.WIZ_global_data = {mUhl2b: 'AIzaSyntheticTestKey1234567890123'};
  global.fetch = async () => ({
    ok: true, status: 200,
    text: async () => JSON.stringify({fetchConnectorWidgetsResponse: {connectorWidgets: [
      {displayName: 'Google Drive', connectorConfigId: 'google_drive', authorizationState: 'AUTHORIZATION_STATE_NOT_REQUIRED',
       notRequiredReason: 'NOT_REQUIRED_REASON_GOOGLE_ACCOUNT', mcpServer: 'projects/99999/locations/global/mcpServers/x',
       dataConnector: 'projects/99999/locations/global/collections/y/dataConnector'},
    ]}}),
  });
  return await api.listConnectors();
""")
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 1)
        c = out["connectors"][0]
        self.assertEqual(set(c.keys()), {"displayName", "connectorConfigId", "authorizationState", "notRequiredReason"})
        self.assertNotIn("99999", json.dumps(out))

    def test_scrub_redacts_project_numbers(self) -> None:
        self.assertEqual(_scrub("projects/99999999/locations/global/tasks/1"), "projects/[redacted]/locations/global/tasks/1")


if __name__ == "__main__":
    unittest.main()
