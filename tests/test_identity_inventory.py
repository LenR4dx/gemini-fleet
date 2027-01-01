"""Synthetic checks for stable account identity discovery and fail-closed routing."""

import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from gemini_fleet import identities


def target(key: str, index: int, target_id: str, surface: str = "consumer") -> dict:
    return {"identity": key * 64, "index": index, "targetId": target_id, "surface": surface}


class IdentityInventoryTests(unittest.TestCase):
    def test_quota_is_scoped_by_identity_and_historical_enterprise_failures_are_not_current_quota(self) -> None:
        from gemini_fleet import account_quota
        accounts = [
            {"accountKey": "a" * 64, "surface": "enterprise", "fleetSlot": 0, "indexes": [0], "status": "DISCOVERED"},
            {"accountKey": "b" * 64, "surface": "consumer", "fleetSlot": 1, "indexes": [2], "status": "DISCOVERED"},
        ]
        def evaluate(key, expression, **kwargs):
            if key == "a" * 64:
                return {"ok": True, "reasons": ["QUOTA_EXHAUSTED"], "email": "synthetic@example.invalid"}
            self.assertIn("fleetAccountIndex", expression)
            return {"ok": True, "acct": 2, "pools": [{"poolType": "GXU_WEEKLY"}]}
        with mock.patch.object(account_quota, "refresh_identity_inventory", return_value={"accounts": accounts}), \
             mock.patch.object(account_quota, "scoped_eval", side_effect=evaluate):
            rows = account_quota.identity_quotas()
        self.assertEqual(rows[0]["quotaStatus"], "UNKNOWN")
        self.assertIsNone(rows[0]["remainingQuota"])
        self.assertEqual(rows[0]["historicalReasons"], ["QUOTA_EXHAUSTED"])
        self.assertNotIn("email", rows[0])
        self.assertEqual(rows[1]["acct"], 1)
        self.assertEqual(rows[1]["authuserIndex"], 2)
        self.assertEqual(rows[1]["pools"][0]["poolType"], "GXU_WEEKLY")

    def test_quota_slot_selection_fails_closed_on_collision(self) -> None:
        from gemini_fleet.account_quota import select_slot_quotas
        rows = [{"acct": 0, "surface": "enterprise"}, {"acct": 0, "surface": "consumer"}, {"acct": 1}]
        selected = select_slot_quotas(rows, [0, 1, 2])
        self.assertEqual(selected[0]["error"], "account_slot_ambiguous")
        self.assertEqual(selected[1]["acct"], 1)
        self.assertEqual(selected[2]["error"], "account_slot_unavailable")

    def test_task_listing_routes_using_stable_identity_and_current_index(self) -> None:
        from gemini_fleet import account_tasks
        account = {"accountKey": "a" * 64, "surface": "consumer", "fleetSlot": 1,
                   "indexes": [2], "status": "DISCOVERED"}
        def evaluate(key, expression, **_kwargs):
            self.assertEqual(key, "a" * 64)
            self.assertIn("const acct = fleetAccountIndex", expression)
            return {"ok": True, "authuserIndex": 2, "convs": [], "count": 0}
        with mock.patch.object(account_tasks, "refresh_identity_inventory", return_value={"accounts": [account]}), \
             mock.patch.object(account_tasks, "scoped_eval", side_effect=evaluate):
            result = account_tasks.list_slot_convs(1)
        self.assertEqual(result["acct"], 1)
        self.assertEqual(result["authuserIndex"], 2)
        self.assertTrue(result["ok"])

    def test_task_listing_refuses_ambiguous_slot(self) -> None:
        from gemini_fleet import account_tasks
        accounts = [{"fleetSlot": 0, "status": "DISCOVERED"}, {"fleetSlot": 0, "status": "DISCOVERED"}]
        with mock.patch.object(account_tasks, "refresh_identity_inventory", return_value={"accounts": accounts}), \
             mock.patch.object(account_tasks, "scoped_eval") as evaluate:
            result = account_tasks.list_slot_convs(0)
        self.assertEqual(result["error"], "account_slot_ambiguous")
        evaluate.assert_not_called()

    def test_live_cookie_identity_is_checked_and_index_is_not_identity(self) -> None:
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        script = r'''
const create = require(process.env.EXPRESSION_MODULE);
global.crypto = require('crypto').webcrypto;
global.window = {WIZ_global_data: {oPEP7c: 'synthetic@example.invalid'}};
global.location = {origin: 'https://gemini.google.com', pathname: '/u/1/app'};
let liveEmail = 'synthetic@example.invalid';
global.fetch = async () => ({ok: true, type: 'basic', text: async () => JSON.stringify({oPEP7c: liveEmail})});
const run = new Function('return ' + create('a'.repeat(64)));
(async () => {
 const one = await run();
 location.pathname = '/u/2/app';
 const two = await run();
 liveEmail = 'different@example.invalid';
 const mismatch = await run();
 process.stdout.write(JSON.stringify({same: one.identity === two.identity, indexes: [one.index, two.index], mismatch}));
})();
'''
        module = identities.REPO_ROOT / "scripts" / "cdp-identity-expression.js"
        out = subprocess.run(["node", "-e", script], env={**os.environ, "EXPRESSION_MODULE": str(module)},
                             capture_output=True, text=True, check=True)
        data = json.loads(out.stdout)
        self.assertTrue(data["same"])
        self.assertEqual(data["indexes"], [1, 2])
        self.assertIsNone(data["mismatch"])

    def test_reordering_keeps_identity_and_no_private_metadata_is_stored(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = pathlib.Path(td) / "identities.json"
            first = [target("a", 1, "tab-a"), target("b", 2, "tab-b")]
            second = [target("a", 2, "new-tab-a"), target("b", 1, "new-tab-b")]
            with mock.patch.object(identities, "IDENTITIES_FILE", path), \
                 mock.patch.object(identities, "collect_targets", side_effect=[first, second]):
                before = identities.refresh_identity_inventory()
                after = identities.refresh_identity_inventory()
            self.assertEqual({r["accountKey"] for r in before["accounts"]}, {r["accountKey"] for r in after["accounts"]})
            self.assertEqual({r["accountKey"]: r["indexes"] for r in after["accounts"]}, {"a" * 64: [2], "b" * 64: [1]})
            self.assertEqual({r["accountKey"]: r["fleetSlot"] for r in after["accounts"]}, {"a" * 64: 1, "b" * 64: 2})
            stored = path.read_text()
            self.assertNotIn("tab-a", stored)
            self.assertNotIn("@", stored)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(identities.resolve_account_target("a" * 64, second)["targetId"], "new-tab-a")

    def test_missing_or_conflicting_targets_never_fall_back_by_index(self) -> None:
        rows = [target("b", 1, "tab-b")]
        with self.assertRaisesRegex(RuntimeError, "account_target_unavailable"):
            identities.resolve_account_target("a" * 64, rows)
        rows = [target("a", 1, "tab-a"), target("a", 2, "tab-b")]
        with self.assertRaisesRegex(RuntimeError, "account_target_ambiguous"):
            identities.resolve_account_target("a" * 64, rows)

    def test_registry_corruption_is_not_silently_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = pathlib.Path(td) / "identities.json"
            path.write_text(json.dumps({"version": 1, "salt": "invalid", "accounts": {}}))
            with mock.patch.object(identities, "IDENTITIES_FILE", path), \
                 mock.patch.object(identities, "collect_targets") as collect:
                with self.assertRaisesRegex(RuntimeError, "Invalid local identity registry"):
                    identities.refresh_identity_inventory()
                collect.assert_not_called()

    def test_scoped_eval_uses_fresh_target_and_does_not_retry_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = pathlib.Path(td) / "identities.json"
            path.write_text(json.dumps({"version": 1, "salt": "c" * 64,
                                       "accounts": {"a" * 64: {"surface": "consumer"}}}))
            seen = []

            def run(_cmd, **kwargs):
                seen.append(json.loads(kwargs["input"]))
                return mock.Mock(stdout=json.dumps({"ok": False, "error": "account_identity_mismatch"}))

            with mock.patch.object(identities, "IDENTITIES_FILE", path), \
                 mock.patch.object(identities, "collect_targets", return_value=[target("a", 2, "new-tab")]), \
                 mock.patch.object(identities, "_attached_cdp_url", return_value="ws://localhost:9222/devtools/browser/test"), \
                 mock.patch.object(identities.subprocess, "run", side_effect=run):
                with self.assertRaisesRegex(RuntimeError, "account_identity_mismatch"):
                    identities.scoped_eval("a" * 64, "fleetAccountIndex")
            self.assertEqual(len(seen), 1)
            self.assertEqual(seen[0]["targetId"], "new-tab")
            self.assertEqual(seen[0]["identity"], "a" * 64)


if __name__ == "__main__":
    unittest.main()
