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

    def test_ui_action_bridge_is_idempotent_and_fails_closed_on_identity_mismatch(self) -> None:
        from gemini_fleet.panel import actions
        from gemini_fleet import config
        from gemini_fleet.backend import state

        key = "a" * 64
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(actions, "PROCESSED_UI_ACTIONS_FILE", root / "actions.json"), \
                 mock.patch.object(config, "STATE_LOCK_FILE", root / "state.lock"), \
                 mock.patch.object(state, "SESSIONS_FILE", root / "sessions.json"), \
                 mock.patch.object(state, "STATE_FILE", root / "state.json"):
                state.save_sessions_raw([{"acct": 1, "name": "w1", "convId": "abc", "surface": "consumer", "accountKey": key, "project": "demo"}])
                # Wrong accountKey must fail closed without calling RPC
                with mock.patch("gemini_fleet.account_tasks.identity_abort") as abort:
                    bad = actions.execute_ui_action({"actionId": "act_mismatch_1", "type": "ABORT_WORKER",
                                                     "accountKey": "b" * 64, "name": "w1", "convId": "abc"})
                self.assertFalse(bad["ok"])
                self.assertEqual(bad["error"], "worker_identity_mismatch_or_unavailable")
                abort.assert_not_called()

                # Same actionId submitted twice executes mutating action ONLY once
                with mock.patch("gemini_fleet.account_tasks.identity_abort", return_value={"ok": True, "convId": "abc"}) as abort:
                    first = actions.execute_ui_action({"actionId": "act_abort_0001", "type": "ABORT_WORKER",
                                                       "accountKey": key, "name": "w1", "convId": "abc"})
                    second = actions.execute_ui_action({"actionId": "act_abort_0001", "type": "ABORT_WORKER",
                                                        "accountKey": key, "name": "w1", "convId": "abc"})
                self.assertTrue(first["ok"])
                self.assertTrue(second["ok"])
                self.assertTrue(second.get("deduplicated"))
                self.assertEqual(abort.call_count, 1)

    def test_ui_action_bridge_routes_all_identity_actions(self) -> None:
        from gemini_fleet.panel import actions
        from gemini_fleet import config
        from gemini_fleet.backend import state

        key = "a" * 64
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(actions, "PROCESSED_UI_ACTIONS_FILE", root / "actions.json"), \
                 mock.patch.object(config, "STATE_LOCK_FILE", root / "state.lock"), \
                 mock.patch.object(state, "SESSIONS_FILE", root / "sessions.json"), \
                 mock.patch.object(state, "STATE_FILE", root / "state.json"):
                state.save_sessions_raw([{"acct": 1, "name": "w1", "convId": "abc", "surface": "consumer", "accountKey": key, "project": "demo"}])
                inv = {"accounts": [{"accountKey": key, "surface": "consumer", "fleetSlot": 1, "status": "DISCOVERED"}]}
                with mock.patch("gemini_fleet.identities.refresh_identity_inventory", return_value=inv), \
                     mock.patch("gemini_fleet.account_dispatch.identity_new_worker", return_value={"ok": True, "convId": "new1"}) as nw, \
                     mock.patch("gemini_fleet.account_tasks.identity_result", return_value={"respFull": "hi", "artifacts": []}) as ir, \
                     mock.patch("gemini_fleet.account_tasks.identity_release", return_value=[{"ok": True, "localReleased": True}]) as rel, \
                     mock.patch("gemini_fleet.account_approval.inspect_consumer_approval", return_value={"ok": True, "card": {"fingerprint": "f" * 64}}) as ic, \
                     mock.patch("gemini_fleet.account_tasks.identity_approve", return_value={"ok": True}) as ap:
                    self.assertTrue(actions.execute_ui_action({"actionId": "id_refresh_1", "type": "REFRESH_NOW"})["refreshRequested"])
                    self.assertTrue(actions.execute_ui_action({"actionId": "id_new_work_1", "type": "NEW_WORKER", "accountKey": key, "prompt": "hi", "model": "Neon"})["ok"])
                    self.assertTrue(actions.execute_ui_action({"actionId": "id_fetch_res1", "type": "FETCH_RESULT", "accountKey": key, "name": "w1", "convId": "abc"})["ok"])
                    self.assertTrue(actions.execute_ui_action({"actionId": "id_insp_card1", "type": "INSPECT_APPROVAL_CARD", "accountKey": key, "name": "w1", "convId": "abc"})["ok"])
                    self.assertTrue(actions.execute_ui_action({"actionId": "id_conf_appr1", "type": "CONFIRM_APPROVAL", "accountKey": key, "name": "w1", "convId": "abc", "fingerprint": "f" * 64, "actionIndex": 0})["ok"])
                    self.assertTrue(actions.execute_ui_action({"actionId": "id_release_01", "type": "RELEASE_WORKER", "accountKey": key, "name": "w1", "convId": "abc"})["ok"])
                nw.assert_called_once()
                ir.assert_called_once()
                ic.assert_called_once()
                ap.assert_called_once()
                rel.assert_called_once()

    def test_panel_drain_and_apply_ui_action_result(self) -> None:
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        script = r'''
const fs=require('fs'), s=fs.readFileSync(process.env.BOOT,'utf8');
const a=s.indexOf('    applyIdentitySnapshot: (snapshot) => {');
const b=s.indexOf('    updateResources:',a);
const state={identityMode:true,accounts:{},sessions:{'1:abc':{acct:1,convId:'abc',name:'w1'}},resources:null,
  uiActionOutbox:[{actionId:'id_00001',type:'FETCH_RESULT'}],uiActionResults:{},uiBridgeLastSeenTs:0,
  approvalCards:{},pendingCreations:[],cooldowns:{}};
const window={__ZED_FLEET_PANEL__:{seedSessions:(items)=>{for(const x of items)state.sessions[x.name]=x;}}};
const api=new Function('state','window','acctSessions','persistState','renderAll','addLog',`return ({${s.slice(a,b)}});`)(
  state,window,(n)=>Object.values(state.sessions).filter(x=>x.acct===n),()=>{},()=>{},()=>{}
);
api.applyIdentitySnapshot({accounts:[{acct:1,surface:'consumer',ok:true,models:['Neon'],modelsVerified:true}],
  sessions:[{acct:1,convId:'abc',name:'w1'}],pendingCreations:[{operationId:'op1'}],cooldowns:{x:{remainingSecs:30}},bridgeActive:true});
const drained=api.drainUiActions();
const secondDrain=api.drainUiActions();
api.applyUiActionResult('id_00001',{ok:true,type:'FETCH_RESULT',acct:1,convId:'abc',respFull:'DONE_TEXT',completeness:'COMPLETE',resultSource:'widgetStreamTask'});
process.stdout.write(JSON.stringify({drainedLen:drained.length,secondDrainLen:secondDrain.length,
  pendingLen:state.pendingCreations.length,respFull:state.sessions['1:abc'].respFull,
  completeness:state.sessions['1:abc'].completeness,bridgeSet:state.uiBridgeLastSeenTs>0,
  models:state.accounts[1].models}));
'''
        result = subprocess.run(["node", "-e", script], env={**os.environ, "BOOT": str(ROOT / "panel/src/70_bootstrap.js")},
                                capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        self.assertEqual(data["drainedLen"], 1)
        self.assertEqual(data["secondDrainLen"], 0)
        self.assertEqual(data["pendingLen"], 1)
        self.assertEqual(data["respFull"], "DONE_TEXT")
        self.assertEqual(data["completeness"], "COMPLETE")
        self.assertTrue(data["bridgeSet"])
        self.assertEqual(data["models"], ["Neon"])


if __name__ == "__main__":
    unittest.main()
