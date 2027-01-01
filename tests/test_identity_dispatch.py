"""Synthetic tests for identity-bound creation and ambiguous-outcome handling."""

import base64
import json
import pathlib
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from gemini_fleet import account_dispatch, account_tasks
from gemini_fleet import config
from gemini_fleet.backend import dispatch, state


class IdentityDispatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        for obj, attr, value in ((account_dispatch, "PENDING_CREATIONS_FILE", root / "pending.json"),
                                 (config, "STATE_LOCK_FILE", root / "state.lock"),
                                 (state, "SESSIONS_FILE", root / "sessions.json"),
                                 (state, "STATE_FILE", root / "state.json")):
            patch = mock.patch.object(obj, attr, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)
        self.account = {"accountKey": "a" * 64, "surface": "consumer", "fleetSlot": 1,
                        "indexes": [2], "status": "DISCOVERED"}

    def test_creation_uses_identity_current_index_and_registers_account_key(self) -> None:
        def evaluate(key, expression, **_kwargs):
            self.assertEqual(key, self.account["accountKey"])
            self.assertIn("acct: fleetAccountIndex", expression)
            return {"send": {"ok": True, "convId": "abc123", "requestedThinkingLevel": "HIGH"},
                    "verify": {"reqId": "r1", "thinkingLevel": "HIGH"}}
        with mock.patch.object(account_dispatch, "refresh_identity_inventory", return_value={"accounts": [self.account]}), \
             mock.patch.object(account_dispatch, "scoped_eval", side_effect=evaluate), \
             mock.patch.object(dispatch, "reserve_webui_launch_slot"):
            result = account_dispatch.identity_new_worker(1, "test", name="worker", project="demo")
        self.assertTrue(result["ok"])
        self.assertTrue(result["effortVerified"])
        row = state.load_sessions_raw()[0]
        self.assertEqual((row["acct"], row["accountKey"], row["convId"]), (1, "a" * 64, "abc123"))
        journal = json.loads(account_dispatch.PENDING_CREATIONS_FILE.read_text())
        self.assertEqual(journal["operations"][0]["status"], "completed")
        self.assertNotIn("# Project: demo", json.dumps(journal))

    def test_ambiguous_failure_remains_reserved_and_is_not_replayed(self) -> None:
        with mock.patch.object(account_dispatch, "refresh_identity_inventory", return_value={"accounts": [self.account]}), \
             mock.patch.object(account_dispatch, "scoped_eval", side_effect=RuntimeError("scoped_evaluation_outcome_unknown")) as send, \
             mock.patch.object(dispatch, "reserve_webui_launch_slot"):
            first = account_dispatch.identity_new_worker(1, "private prompt", name="worker")
            self.assertEqual(first["error"], "creation_outcome_unknown")
            with self.assertRaisesRegex(RuntimeError, "creation_reconciliation_required"):
                account_dispatch.identity_new_worker(1, "private prompt", name="worker")
        self.assertEqual(send.call_count, 1)
        journal = json.loads(account_dispatch.PENDING_CREATIONS_FILE.read_text())
        self.assertEqual(journal["operations"][0]["status"], "unknown")
        self.assertNotIn("private prompt", json.dumps(journal))
        self.assertTrue(state.slot_has_active_lease(state.load_sessions_raw()[0], now=10**12))
        self.assertEqual(state.list_free_slots(acct=1), [])

    def test_failed_attachment_does_not_submit_worker_or_hold_reservation(self) -> None:
        with mock.patch.object(account_dispatch, "refresh_identity_inventory", return_value={"accounts": [self.account]}), \
             mock.patch.object(account_dispatch, "scoped_eval") as send, \
             mock.patch.object(dispatch, "reserve_webui_launch_slot"), \
             mock.patch("gemini_fleet.account_upload.identity_upload_attachment", side_effect=RuntimeError("upload failed")):
            result = account_dispatch.identity_new_worker(1, "test", name="worker", attachments=["file.txt"])
        self.assertEqual(result["error"], "attachment_or_preparation_failed")
        send.assert_not_called()
        self.assertEqual(account_dispatch.list_pending_creations(), [])
        self.assertNotIn("pendingOperation", state.load_sessions_raw()[0])

    def test_attachment_spec_goes_only_to_bound_account(self) -> None:
        attachment = {"name": "test.txt", "blob": {"blobId": "test-blob"}}
        with mock.patch.object(account_dispatch, "refresh_identity_inventory", return_value={"accounts": [self.account]}), \
             mock.patch.object(dispatch, "reserve_webui_launch_slot"), \
             mock.patch("gemini_fleet.account_upload.identity_upload_attachment", return_value=attachment) as upload, \
             mock.patch.object(account_dispatch, "scoped_eval", return_value={"send": {"ok": True, "convId": "abc"}, "verify": {}}) as send:
            result = account_dispatch.identity_new_worker(1, "test", name="worker", attachments=["test.txt"])
        self.assertTrue(result["ok"])
        self.assertEqual(upload.call_args.args[0], self.account["accountKey"])
        self.assertEqual(send.call_args.args[0], self.account["accountKey"])
        self.assertIn('"blobId": "test-blob"', send.call_args.args[1])

    def test_failed_followup_upload_preserves_existing_conversation(self) -> None:
        account_dispatch._register_created(self.account, "worker", "abc123", "", "test", "Neon", "high", "demo", "old")
        target = state.load_tracked_conversations()[0]
        with mock.patch.object(account_tasks, "identity_scan", return_value=[{"candState": [2], "respId": "old"}]), \
             mock.patch("gemini_fleet.identities.identity_target_snapshot", return_value=[]), \
             mock.patch("gemini_fleet.account_upload.identity_upload_attachment", side_effect=RuntimeError("upload failed")), \
             mock.patch.object(account_dispatch, "scoped_eval") as send:
            result = account_dispatch.identity_followup(target, "test", project="demo", attachments=["test.txt"])
        self.assertEqual(result["error"], "attachment_or_preparation_failed")
        send.assert_not_called()
        self.assertEqual(state.load_sessions_raw()[0]["convId"], "abc123")
        self.assertEqual(account_dispatch.list_pending_creations(), [])

    def test_simultaneous_same_name_reservation_has_one_winner(self) -> None:
        def reserve(_):
            try:
                account_dispatch._begin_creation(self.account, "worker", "demo")
                return "reserved"
            except RuntimeError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(reserve, range(2)))
        self.assertCountEqual(outcomes, ["reserved", "creation_reconciliation_required"])

    def test_release_with_permission_denied_is_local_only_and_preserves_history(self) -> None:
        account = {**self.account, "surface": "enterprise", "fleetSlot": 0}
        account_dispatch._register_created(account, "worker", "123456", "agent", "test", "Neon", "high", "demo", None)
        target = state.load_tracked_conversations()[0]
        with mock.patch.object(account_tasks, "identity_scan", return_value=[{"candState": [2]}]), \
             mock.patch.object(account_tasks, "scoped_eval", return_value={"ok": False, "status": 403, "error": "PERMISSION_DENIED"}):
            result = account_tasks.identity_release([target], project="demo")[0]
        self.assertTrue(result["ok"])
        self.assertTrue(result["localReleased"])
        self.assertFalse(result["remoteDeleted"])
        self.assertEqual(result["remoteError"], "PERMISSION_DENIED")
        self.assertIsNone(state.load_sessions_raw()[0]["convId"])
        record = state.load_state()["convs"]["ent:0:123456"]
        self.assertEqual(record["kind"], "RELEASED")
        self.assertTrue(record["history"])

    def test_cancel_refuses_unbound_worker_without_rpc(self) -> None:
        with mock.patch.object(account_tasks, "scoped_eval") as evaluate:
            result = account_tasks.identity_abort({"name": "w", "acct": 0, "surface": "enterprise", "convId": "1234"})
        self.assertEqual(result["error"], "account_identity_unbound")
        evaluate.assert_not_called()

    def test_unconfirmed_remote_delete_preserves_local_worker(self) -> None:
        account_dispatch._register_created(self.account, "worker", "abc123", "", "test", "Neon", "high", "demo", None)
        target = state.load_tracked_conversations()[0]
        with mock.patch.object(account_tasks, "identity_scan", return_value=[{"candState": [2]}]), \
             mock.patch.object(account_tasks, "scoped_eval", return_value={"ok": False, "status": 200}):
            result = account_tasks.identity_release([target], project="demo")[0]
        self.assertFalse(result["ok"])
        self.assertIsNone(result["remoteDeleted"])
        self.assertEqual(state.load_sessions_raw()[0]["convId"], "abc123")

    def test_download_rejects_spoofed_host_without_fetch(self) -> None:
        target = {"name": "w", "acct": 1, "surface": "consumer", "convId": "abc", "accountKey": "a" * 64}
        with mock.patch.object(account_tasks, "identity_scan", return_value=[{"dlUrls": ["https://contribution.usercontent.google.com.evil.example/download"]}]), \
             mock.patch.object(account_tasks, "scoped_eval") as evaluate:
            result = account_tasks.identity_download(target, self.tmp.name)
        self.assertEqual(result["error"], "untrusted_download_url")
        evaluate.assert_not_called()

    def test_download_uses_current_index_and_does_not_overwrite(self) -> None:
        target = {"name": "w", "acct": 1, "surface": "consumer", "convId": "abc", "accountKey": "a" * 64}
        scan = {"dlUrls": ["https://contribution.usercontent.google.com/download?authuser=1"], "zipNames": ["result.zip"]}
        def evaluate(_key, expression, **_kwargs):
            self.assertIn("String(fleetAccountIndex)", expression)
            return {"ok": True, "bytes": 3, "data": base64.b64encode(b"zip").decode(), "contentDisposition": ""}
        with mock.patch.object(account_tasks, "identity_scan", return_value=[scan]), \
             mock.patch.object(account_tasks, "scoped_eval", side_effect=evaluate), \
             mock.patch.object(state, "record_conv_action", return_value={}):
            first = account_tasks.identity_download(target, self.tmp.name)
            second = account_tasks.identity_download(target, self.tmp.name)
        self.assertTrue(first["ok"])
        self.assertFalse(second["ok"])
        self.assertEqual((pathlib.Path(self.tmp.name) / "result.zip").read_bytes(), b"zip")

    def test_approval_never_runs_from_watcher(self) -> None:
        target = {"name": "w", "acct": 0, "surface": "enterprise", "convId": "123", "accountKey": "a" * 64}
        with mock.patch.object(account_tasks, "scoped_eval") as evaluate:
            result = account_tasks.identity_approve(target, actor="watcher")
        self.assertEqual(result["error"], "approval_requires_explicit_action")
        evaluate.assert_not_called()

    def test_consumer_followup_preserves_history_and_uses_bound_identity(self) -> None:
        account_dispatch._register_created(self.account, "worker", "abc123", "", "initial", "Neon", "high", "demo", "old")
        target = state.load_tracked_conversations()[0]
        def evaluate(key, expression, **_kwargs):
            self.assertEqual(key, self.account["accountKey"])
            self.assertIn("acct:fleetAccountIndex", expression)
            return {"send": {"ok": True, "reqId": "new"}, "verify": {"reqId": "new"}}
        with mock.patch.object(account_tasks, "identity_scan", return_value=[{"candState": [2], "respId": "old"}]), \
             mock.patch.object(account_dispatch, "scoped_eval", side_effect=evaluate):
            result = account_dispatch.identity_followup(target, "continue", project="demo")
        self.assertTrue(result["ok"])
        rec = state.load_state()["convs"]["1:abc123"]
        self.assertEqual(rec["respId"], "new")
        self.assertEqual(rec["respFull"], "")
        self.assertTrue(rec["history"])

    def test_enterprise_followup_does_not_retarget_without_verified_parent(self) -> None:
        account = {**self.account, "surface": "enterprise", "fleetSlot": 0}
        account_dispatch._register_created(account, "worker", "123456", "agent", "initial", "Neon", "high", "demo", None)
        target = state.load_tracked_conversations()[0]
        with mock.patch.object(account_tasks, "identity_scan", return_value=[{"candState": [2]}]), \
             mock.patch.object(account_dispatch, "scoped_eval", return_value={"created": {"ok": True, "taskId": "123457", "agentId": "agent"}, "contextVerified": False}):
            result = account_dispatch.identity_followup(target, "continue", project="demo")
        self.assertEqual(result["error"], "followup_context_unverified")
        self.assertEqual(state.load_sessions_raw()[0]["convId"], "123456")
        self.assertIn("ent:0:123456", state.load_state()["convs"])
        journal = json.loads(account_dispatch.PENDING_CREATIONS_FILE.read_text())
        self.assertEqual(journal["operations"][0]["taskId"], "123457")

    def test_enterprise_followup_preserves_parent_record_after_verification(self) -> None:
        account = {**self.account, "surface": "enterprise", "fleetSlot": 0}
        account_dispatch._register_created(account, "worker", "123456", "agent", "initial", "Neon", "high", "demo", None)
        target = state.load_tracked_conversations()[0]
        with mock.patch.object(account_tasks, "identity_scan", return_value=[{"candState": [2]}]), \
             mock.patch.object(account_dispatch, "scoped_eval", return_value={"created": {"ok": True, "taskId": "123457", "agentId": "agent"}, "contextVerified": True}):
            result = account_dispatch.identity_followup(target, "continue", project="demo")
        self.assertTrue(result["ok"])
        self.assertEqual(state.load_sessions_raw()[0]["convId"], "123457")
        records = state.load_state()["convs"]
        self.assertIn("ent:0:123456", records)
        self.assertEqual(records["ent:0:123457"]["parentTaskId"], "123456")


if __name__ == "__main__":
    unittest.main()
