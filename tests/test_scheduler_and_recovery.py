"""Tests for heterogeneous scheduling, cooldowns, reconciliation, and identity-safe recovery."""

from __future__ import annotations

import argparse
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from gemini_fleet import account_dispatch, config, scheduler
from gemini_fleet.backend import state, watcher


class SchedulerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        for obj, attr, value in (
            (scheduler, "ACCOUNT_COOLDOWNS_FILE", root / "cooldowns.json"),
            (scheduler, "ACCOUNT_LIMITS_FILE", root / "limits.json"),
            (scheduler, "SCHEDULER_POLICY_FILE", root / "policy.json"),
            (config, "STATE_LOCK_FILE", root / "state.lock"),
        ):
            p = mock.patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_model_matching_and_restricted_profile_selection(self) -> None:
        pro_models = [{"id": "gemini-4-neon-high", "title": "Gemini Neon (High)"},
                      {"id": "gemini-4-hydrogen-high", "title": "Gemini Hydrogen (High)"}]
        restricted_models = [{"id": "gemini-4-hydrogen-high", "title": "Gemini Hydrogen (High)"},
                             {"id": "gemini-helium-high", "title": "Gemini Helium (High)"}]
        self.assertEqual(scheduler.model_supported_on_account("Neon", pro_models, is_agy=True), (True, "gemini-4-neon-high"))
        self.assertEqual(scheduler.model_supported_on_account("Neon", restricted_models, is_agy=True), (False, None))
        self.assertEqual(scheduler.model_supported_on_account(None, restricted_models, is_agy=True), (True, "gemini-4-hydrogen-high"))
        web_models = [{"title": "Auto", "modeCategory": "MODE_CATEGORY_FLASH_LITE", "disabled": False},
                      {"title": "Neon", "modeCategory": "MODE_CATEGORY_PRO", "disabled": True}]
        self.assertEqual(scheduler.model_supported_on_account("Neon", web_models), (False, None))
        self.assertEqual(scheduler.model_supported_on_account(None, web_models), (True, "Auto"))

    def test_cooldown_respects_retry_after_and_expires(self) -> None:
        scheduler.record_cooldown("acct-a", 60, "HTTP_429", retry_after="120", now=1000.0)
        active = scheduler.get_active_cooldowns(now=1050.0)
        self.assertIn("acct-a", active)
        self.assertEqual(active["acct-a"]["remainingSecs"], 70.0)
        self.assertEqual(scheduler.get_active_cooldowns(now=1121.0), {})

    def test_dispatch_respects_attachments_models_quotas_cooldowns_and_priority(self) -> None:
        web = [
            {"acct": 0, "accountKey": "e" * 64, "surface": "enterprise", "ok": True, "status": "DISCOVERED",
             "models": ["Auto", "Neon"], "modelsVerified": True},
            {"acct": 1, "accountKey": "p" * 64, "surface": "consumer", "ok": True, "status": "DISCOVERED",
             "pct5h": 10.0, "pctWeekly": 20.0, "models": [{"title": "Neon", "disabled": False}], "modelsVerified": True},
            {"acct": 2, "accountKey": "r" * 64, "surface": "consumer", "ok": True, "status": "DISCOVERED",
             "pct5h": 99.0, "pctWeekly": 10.0, "models": [{"title": "Neon", "disabled": False}], "modelsVerified": True},
        ]
        agy = [
            {"profile": "gemini0", "signedIn": True, "hasGeminiQuota": True, "cooledDown": False,
             "weeklyRemainingPct": 40.0, "modelsStatus": "DISCOVERED",
             "availableModels": [{"id": "gemini-4-neon-high"}]},
            {"profile": "gemini2", "signedIn": True, "hasGeminiQuota": True, "cooledDown": False,
             "weeklyRemainingPct": 95.0, "modelsStatus": "DISCOVERED",
             "availableModels": [{"id": "gemini-4-hydrogen-high"}]},
        ]
        jobs = [
            {"id": "low", "model": "Carbon", "priority": 1},
            {"id": "att", "attachments": ["a.txt"], "model": "Neon", "priority": 10},
            {"id": "h", "model": "Hydrogen", "priority": 5},
        ]
        plan = scheduler.plan_heterogeneous_dispatch(
            jobs, web_accounts=web, agy_profiles=agy, cooldowns={},
            limits={"byAccountKey": {}, "bySlot": {}, "bySurface": {"enterprise": 1, "consumer": 1}},
        )
        by_id = {a["jobId"]: a for a in plan["assignments"]}
        # Attachment job must route ONLY to eligible Consumer slot 1 (not Enterprise 0, not exhausted Consumer 2).
        self.assertEqual(by_id["att"]["acct"], 1)
        self.assertEqual(by_id["att"]["surface"], "consumer")
        # Hydrogen job routes to AGY gemini2 (only verified Hydrogen candidate).
        self.assertEqual(by_id["h"]["profile"], "gemini2")
        self.assertEqual(by_id["h"]["model"], "gemini-4-hydrogen-high")
        # Carbon job is unassigned with explicit model_unavailable backpressure.
        self.assertEqual(plan["unassignedDetails"][0]["jobId"], "low")
        self.assertEqual(plan["unassignedDetails"][0]["reason"], "model_unavailable")
        self.assertIn("model_unavailable", plan["unassignedDetails"][0]["allReasons"])
        self.assertIn("quota_exhausted", plan["unassignedDetails"][0]["allReasons"])
        self.assertIn("concurrency_limit", plan["unassignedDetails"][0]["allReasons"])

    def test_concurrency_limit_counts_pending_creations_and_cooldown_blocks(self) -> None:
        web = [
            {"acct": 1, "accountKey": "a" * 64, "surface": "consumer", "ok": True, "status": "DISCOVERED",
             "pct5h": 5.0, "pctWeekly": 5.0, "models": ["Neon"], "modelsVerified": True},
        ]
        plan = scheduler.plan_heterogeneous_dispatch(
            [{"id": "j1", "model": "Neon"}],
            web_accounts=web,
            pending_creations=[{"accountKey": "a" * 64, "status": "unknown"}],
            limits={"byAccountKey": {}, "bySlot": {}, "bySurface": {"consumer": 1, "enterprise": 1}},
        )
        self.assertEqual(plan["planned"], 0)
        self.assertEqual(plan["unassignedDetails"][0]["reason"], "concurrency_limit")

        plan_cd = scheduler.plan_heterogeneous_dispatch(
            [{"id": "j2", "model": "Neon"}],
            web_accounts=web,
            cooldowns={"a" * 64: {"remainingSecs": 90}},
        )
        self.assertEqual(plan_cd["planned"], 0)
        self.assertEqual(plan_cd["unassignedDetails"][0]["reason"], "cooldown_active")

    def test_consumer_pacer_marks_second_job_on_same_account_as_queued(self) -> None:
        web = [
            {"acct": 1, "accountKey": "a" * 64, "surface": "consumer", "ok": True, "status": "DISCOVERED",
             "pct5h": 5.0, "pctWeekly": 5.0, "models": ["Neon"], "modelsVerified": True},
        ]
        plan = scheduler.plan_heterogeneous_dispatch(
            [{"id": "j1", "model": "Neon"}, {"id": "j2", "model": "Neon"}],
            web_accounts=web,
            pacer_state={"byAcct": {"1": {"ready": True}}},
            limits={"byAccountKey": {}, "bySlot": {}, "bySurface": {"consumer": 2, "enterprise": 2}},
        )
        self.assertEqual(plan["planned"], 2)
        self.assertEqual([a["queued"] for a in plan["assignments"]], [False, True])

    def test_enterprise_web_is_opt_in_only_for_auto_dispatch(self) -> None:
        web = [
            {"acct": 0, "accountKey": "e" * 64, "surface": "enterprise", "ok": True, "status": "DISCOVERED",
             "models": ["Neon"], "modelsVerified": True},
        ]
        agy = [
            {"profile": "gemini1", "signedIn": True, "hasGeminiQuota": True, "cooledDown": False,
             "weeklyRemainingPct": 90.0, "fiveHourRemainingPct": 70.0, "modelsStatus": "DISCOVERED",
             "availableModels": [{"id": "gemini-4-neon-high"}]},
        ]
        # Default policy: enterpriseAutoDispatch is False -> routes to AGY, never Enterprise Web.
        auto_plan = scheduler.plan_heterogeneous_dispatch([{"id": "j1", "model": "Neon"}], web_accounts=web, agy_profiles=agy)
        self.assertEqual(auto_plan["assignments"][0]["service"], "agy")

        only_ent = scheduler.plan_heterogeneous_dispatch([{"id": "j1", "model": "Neon"}], web_accounts=web)
        self.assertEqual(only_ent["planned"], 0)
        self.assertEqual(only_ent["unassignedDetails"][0]["reason"], "enterprise_opt_in_only")

        # Explicit preferredLane="enterprise" still works even while auto-dispatch is disabled.
        explicit = scheduler.plan_heterogeneous_dispatch(
            [{"id": "j1", "model": "Neon", "preferredLane": "enterprise"}], web_accounts=web, agy_profiles=agy
        )
        self.assertEqual(explicit["assignments"][0]["surface"], "enterprise")

        # Opting in via saved policy enables automatic dispatch to Enterprise Web.
        scheduler.save_scheduler_policy({"enterpriseAutoDispatch": True})
        opted_in = scheduler.plan_heterogeneous_dispatch([{"id": "j1", "model": "Neon"}], web_accounts=web)
        self.assertEqual(opted_in["assignments"][0]["surface"], "enterprise")

    def test_reserve_floor_holds_back_low_quota_agy_profiles(self) -> None:
        agy = [
            {"profile": "gemini0", "signedIn": True, "hasGeminiQuota": True, "cooledDown": False,
             "weeklyRemainingPct": 26.7, "fiveHourRemainingPct": 69.3, "modelsStatus": "DISCOVERED",
             "availableModels": [{"id": "gemini-4-neon-high"}]},
            {"profile": "gemini1", "signedIn": True, "hasGeminiQuota": True, "cooledDown": False,
             "weeklyRemainingPct": 90.4, "fiveHourRemainingPct": 68.8, "modelsStatus": "DISCOVERED",
             "availableModels": [{"id": "gemini-4-neon-high"}]},
        ]
        scheduler.save_scheduler_policy({"reserveWeeklyPct": 30.0})
        plan = scheduler.plan_heterogeneous_dispatch([{"id": "j1", "model": "Neon"}], agy_profiles=agy)
        self.assertEqual(plan["assignments"][0]["profile"], "gemini1")

        blocked = scheduler.plan_heterogeneous_dispatch([{"id": "j1", "model": "Neon"}], agy_profiles=[agy[0]])
        self.assertEqual(blocked["planned"], 0)
        self.assertEqual(blocked["unassignedDetails"][0]["reason"], "quota_reserve_floor")


class RecoveryAndCleanupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        for obj, attr, value in (
            (account_dispatch, "PENDING_CREATIONS_FILE", root / "pending.json"),
            (config, "STATE_LOCK_FILE", root / "state.lock"),
            (state, "SESSIONS_FILE", root / "sessions.json"),
            (state, "STATE_FILE", root / "state.json"),
        ):
            p = mock.patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        self.account = {"accountKey": "a" * 64, "surface": "consumer", "fleetSlot": 1, "indexes": [1], "status": "DISCOVERED"}

    def test_reconcile_inspect_attach_and_mark_failed(self) -> None:
        op_id = account_dispatch._begin_creation(self.account, "w1", "demo")
        account_dispatch._mark_creation(op_id, "unknown", error="creation_outcome_unknown")
        inv = {"accounts": [self.account], "_targets": []}
        with mock.patch.object(account_dispatch, "refresh_identity_inventory", return_value=inv), \
             mock.patch("gemini_fleet.account_tasks.identity_list_convs", return_value={
                 "ok": True, "convs": [{"convId": "remote99", "title": "demo task"}],
             }):
            inspected = account_dispatch.reconcile_pending_creations()
            self.assertTrue(inspected["requiresManualDecision"])
            self.assertEqual(inspected["pending"][0]["candidates"][0]["convId"], "remote99")

            wrong = account_dispatch.reconcile_pending_creations(resolve_operation_id=op_id, attach_task_id="missing")
            self.assertEqual(wrong["error"], "task_not_found_on_bound_account")

            attached = account_dispatch.reconcile_pending_creations(resolve_operation_id=op_id, attach_task_id="remote99")
        self.assertTrue(attached["ok"])
        self.assertEqual(attached["convId"], "remote99")
        self.assertEqual(state.load_sessions_raw()[0]["convId"], "remote99")
        self.assertEqual(account_dispatch.list_pending_creations(), [])

        op2 = account_dispatch._begin_creation(self.account, "w2", "demo")
        account_dispatch._mark_creation(op2, "unknown", error="creation_outcome_unknown")
        cleared = account_dispatch.reconcile_pending_creations(resolve_operation_id=op2, mark_failed=True)
        self.assertTrue(cleared["ok"])
        self.assertEqual(cleared["status"], "reconciled_failed")
        row2 = next(e for e in state.load_sessions_raw() if e["name"] == "w2")
        self.assertNotIn("pendingOperation", row2)

    def test_identity_cleanup_protects_unbound_legacy_and_pending_rows(self) -> None:
        key_ent = "e" * 64
        ent_acct = {"accountKey": key_ent, "surface": "enterprise", "fleetSlot": 0}
        account_dispatch._register_created(ent_acct, "ent_done", "111", "ag", "prompt", "Neon", "high", "demo", None)
        with config.state_lock():
            entries = state.load_sessions_raw()
            entries.append({"acct": 1, "name": "legacy_unbound", "convId": "old123", "project": "demo"})
            entries.append({"acct": 1, "name": "pending_w", "convId": None, "project": "demo",
                            "accountKey": "a" * 64, "pendingOperation": "op_keep"})
            state.save_sessions_raw(entries)
            st = state.load_state()
            st.setdefault("convs", {})["1:old123"] = {"name": "legacy_unbound", "acct": 1, "convId": "old123", "project": "demo"}
            state.save_state(st)

        fake_scan = [{"name": "ent_done", "acct": 0, "convId": "111", "project": "demo",
                      "surface": "enterprise", "accountKey": key_ent, "state": "IDLE", "candState": [2], "agentId": "ag"}]
        with mock.patch("gemini_fleet.identities.IDENTITIES_FILE") as m_id, \
             mock.patch("gemini_fleet.account_tasks.identity_scan", return_value=fake_scan) as m_scan, \
             mock.patch("gemini_fleet.account_tasks.identity_release", return_value=[{"ok": True, "localReleased": True, "remoteDeleted": False}]) as m_rel:
            m_id.exists.return_value = True
            res = watcher.backend_cleanup_sessions(
                project="demo", include_done_wait=True, idle_secs=0,
                compact_slots=True, prune_state=True, sync_panel=False,
            )
        self.assertTrue(res["ok"])
        self.assertEqual(res["mode"], "identity")
        # Legacy unbound and pending rows must NEVER be scanned or released.
        self.assertEqual([x["name"] for x in m_scan.call_args.args[0]], ["ent_done"])
        m_rel.assert_called_once()
        remaining_names = {e["name"] for e in state.load_sessions_raw()}
        self.assertIn("legacy_unbound", remaining_names)
        self.assertIn("pending_w", remaining_names)
        self.assertIn("1:old123", state.load_state().get("convs", {}))

    def test_identity_watch_recovers_after_transient_browser_disconnect(self) -> None:
        args = argparse.Namespace(project="demo", daemon=True, timeout=60, interval=10, spacing_ms=250,
                                  zombie_mins=12, zero_step_zombie_mins=5, reap_idle_colab_secs=0)
        calls = {"n": 0}

        def fake_scan(_items, **_kw):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("CDP endpoint unavailable")
            return []

        sleeps = []

        def fake_sleep(secs):
            sleeps.append(secs)
            if len(sleeps) >= 2:
                raise KeyboardInterrupt

        with mock.patch.object(watcher, "load_tracked_conversations", return_value=[{"name": "w", "acct": 1, "convId": "a"}]), \
             mock.patch.object(watcher, "backend_scan", side_effect=fake_scan), \
             mock.patch.object(watcher, "classify_and_update_state", return_value=[]), \
             mock.patch.object(watcher.time, "sleep", side_effect=fake_sleep):
            with self.assertRaises(KeyboardInterrupt):
                watcher._identity_watch(args)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(sleeps[0], 5)


if __name__ == "__main__":
    unittest.main()
