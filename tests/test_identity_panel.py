"""Checks for the identity-bound, backend-fed dashboard snapshot."""

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gemini_fleet.panel import controller

ROOT = Path(__file__).resolve().parents[1]


class IdentityPanelTests(unittest.TestCase):
    def test_snapshot_separates_accounts_and_rejects_ambiguous_slots(self) -> None:
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        script = r'''
const fs=require('fs'), s=fs.readFileSync(process.env.BOOT,'utf8');
const a=s.indexOf('    applyIdentitySnapshot: (snapshot) => {');
const b=s.indexOf('    updateResources:',a);
const state={identityMode:true,accounts:{},sessions:{},resources:null};
const window={__ZED_FLEET_PANEL__:{seedSessions:(items)=>{for(const x of items)state.sessions[x.name]=x;}}};
const api=new Function('state','window','acctSessions','persistState','renderAll',`return ({${s.slice(a,b)}});`)(state,window,(n)=>Object.values(state.sessions).filter(x=>x.acct===n),()=>{},()=>{});
const out=api.applyIdentitySnapshot({accounts:[
 {acct:0,surface:'enterprise',ok:true},
 {acct:1,surface:'consumer',ok:true,subscriptionTier:'TIER1',pools:[{poolType:'GXU_WEEKLY',remainingCredits:42}]},
 {acct:2,surface:'consumer',ok:true},{acct:2,surface:'enterprise',ok:true}
],sessions:[{acct:1,name:'w'}]});
process.stdout.write(JSON.stringify({out,accounts:state.accounts}));
'''
        result = subprocess.run(["node", "-e", script], env={**os.environ, "BOOT": str(ROOT / "panel/src/70_bootstrap.js")},
                                capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        self.assertTrue(data["out"]["ok"])
        self.assertEqual(data["out"]["ambiguousSlots"], 1)
        self.assertEqual(set(data["accounts"]), {"0", "1"})
        self.assertEqual(data["accounts"]["1"]["targetWorkers"], 1)
        self.assertEqual(data["accounts"]["1"]["pools"]["GXU_WEEKLY"]["remainingCredits"], 42)
        self.assertIn("unknown", data["accounts"]["1"]["planLabel"])

    def test_controller_targets_only_the_mounted_identity_panel(self) -> None:
        panel = {"targetId": "target-1", "title": "Gemini Fleet Control Panel", "url": "https://gemini.google.com/u/1/app"}
        target = {"targetId": "target-1", "identity": "a" * 64, "surface": "consumer", "index": 1}
        args = argparse.Namespace(session=controller.BROWSER_SESSION, refresh_resources=False)
        with mock.patch.object(controller, "read_json", return_value={"targetId": "target-1", "session": controller.BROWSER_SESSION}), \
             mock.patch("gemini_fleet.identities.identity_target_snapshot", return_value=[target]), \
             mock.patch("gemini_fleet.account_quota.identity_quotas", return_value=[{"acct": 1, "ok": True}]), \
             mock.patch.object(controller, "refresh_all_worker_statuses"), \
             mock.patch.object(controller, "collect_seed_sessions", return_value=[]), \
             mock.patch.object(controller, "collect_seed_resources", return_value={}), \
             mock.patch("gemini_fleet.identities.scoped_eval", return_value={"ok": True, "accounts": 1}) as execute, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(controller.cmd_sync_dashboard(args), 0)
        self.assertEqual(execute.call_args.args[0], "a" * 64)
        self.assertEqual(execute.call_args.kwargs["targets"], [target])
        self.assertIn("applyIdentitySnapshot", execute.call_args.args[1])

    def test_no_panel_does_not_attempt_identity_execution(self) -> None:
        args = argparse.Namespace(session=controller.BROWSER_SESSION, refresh_resources=False)
        with mock.patch.object(controller, "read_json", return_value=None), \
             mock.patch("gemini_fleet.identities.scoped_eval") as execute, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(controller.cmd_sync_dashboard(args), 1)
        execute.assert_not_called()

    def test_sync_omits_unbound_or_mismatched_sessions(self) -> None:
        panel = {"targetId": "t", "title": "Gemini Fleet Control Panel", "url": "https://gemini.google.com/u/1/app"}
        target = {"targetId": "t", "identity": "a" * 64}
        rows = [{"acct": 1, "accountKey": "correct", "name": "bound"},
                {"acct": 1, "name": "legacy"}, {"acct": 1, "accountKey": "wrong", "name": "mismatch"}]
        args = argparse.Namespace(session=controller.BROWSER_SESSION, refresh_resources=False)
        with mock.patch.object(controller, "read_json", return_value={"targetId": "t", "session": controller.BROWSER_SESSION}), \
             mock.patch("gemini_fleet.identities.identity_target_snapshot", return_value=[target]), \
             mock.patch("gemini_fleet.account_quota.identity_quotas", return_value=[{"acct": 1, "accountKey": "correct"}]), \
             mock.patch.object(controller, "refresh_all_worker_statuses"), \
             mock.patch.object(controller, "collect_seed_sessions", return_value=rows), \
             mock.patch.object(controller, "collect_seed_resources", return_value={}), \
             mock.patch("gemini_fleet.identities.scoped_eval", return_value={"ok": True}) as execute, \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(controller.cmd_sync_dashboard(args), 0)
        self.assertEqual(json.loads(output.getvalue())["omittedUnboundSessions"], 2)
        script = execute.call_args.args[1]
        self.assertIn('"bound"', script)
        self.assertNotIn('"legacy"', script)
        self.assertNotIn('"mismatch"', script)

    def test_refresh_does_not_poll_legacy_unbound_workers(self) -> None:
        workers = [{"name": "bound", "accountKey": "key"}, {"name": "legacy"}]
        with mock.patch("gemini_fleet.identities.IDENTITIES_FILE") as registry, \
             mock.patch("gemini_fleet.backend.state.load_tracked_conversations", return_value=workers), \
             mock.patch("gemini_fleet.backend.rpc.backend_scan", return_value=[]) as scan, \
             mock.patch("gemini_fleet.backend.watcher.classify_and_update_state", return_value=[]):
            registry.exists.return_value = True
            result = controller.refresh_all_worker_statuses()
        self.assertEqual(result["unbound"], 1)
        self.assertEqual(scan.call_args.args[0], [workers[0]])

    def test_dashboard_watcher_syncs_then_stops_cleanly(self) -> None:
        args = argparse.Namespace(session=controller.BROWSER_SESSION, refresh_resources=False, interval=120)
        with tempfile.TemporaryDirectory() as td, \
             mock.patch.object(controller, "STATE_DIR", Path(td)), \
             mock.patch.object(controller, "cmd_sync_dashboard", return_value=0) as sync, \
             mock.patch.object(controller.time, "sleep", side_effect=KeyboardInterrupt):
            self.assertEqual(controller.cmd_watch_dashboard(args), 0)
        sync.assert_called_once_with(args)

    def test_dashboard_watcher_rejects_excessive_polling(self) -> None:
        args = argparse.Namespace(interval=5)
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(controller, "cmd_sync_dashboard") as sync:
            self.assertEqual(controller.cmd_watch_dashboard(args), 1)
        sync.assert_not_called()


if __name__ == "__main__":
    unittest.main()
