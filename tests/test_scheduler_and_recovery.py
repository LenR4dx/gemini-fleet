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


if __name__ == "__main__":
    unittest.main()
