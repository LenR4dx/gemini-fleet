"""Unit tests for session/slot cleanup, <=15/acct compaction, orphan state pruning & ephemeralWipe reaping."""

from __future__ import annotations

import json
import pathlib
import tempfile
import time
import unittest
from unittest import mock

from gemini_fleet.backend import dispatch as bdisp
from gemini_fleet.backend import state as bstate
from gemini_fleet.backend import watcher as bwatch
from gemini_fleet.resources import profiles as rprof


class SessionAndSlotCleanupTests(unittest.TestCase):
    def test_compact_account_slots_caps_to_15_canonicalizes_free_and_preserves_active_and_leased(self) -> None:
        now = time.time()
        entries = [
            {"name": "active_zed", "acct": 0, "convId": "cid111", "project": "zed"},
            {"name": "active_octo", "acct": 0, "convId": "cid222", "project": "octonionic"},
            {"name": "leased_slot", "acct": 0, "convId": None, "project": None, "reservedUntilTs": now + 120},
            {"name": "u0_1", "acct": 0, "convId": None, "project": None},
            {"name": "u0_2", "acct": 0, "convId": None, "project": None},
        ]
        # Add 20 legacy task-named FREE slots on u/0 (total 25 > 15)
        for i in range(20):
            entries.append({"name": f"b_legacy_{i}", "acct": 0, "convId": None, "project": None})

        compacted, info = bstate.compact_account_slots(entries, max_per_acct=15)
        self.assertEqual(len(compacted), 15)
        self.assertEqual(info["dropped"], 10)
        names = {e["name"] for e in compacted}
        # Active & leased slots preserved verbatim
        self.assertIn("active_zed", names)
        self.assertIn("active_octo", names)
        self.assertIn("leased_slot", names)
        # All remaining 12 unleased FREE slots have canonical `u0_<k>` names (no legacy b_legacy_* left)
        free_names = [e["name"] for e in compacted if not e.get("convId") and not bstate.slot_has_active_lease(e, now=now)]
        self.assertEqual(len(free_names), 12)
        for nm in free_names:
            self.assertRegex(nm, r"^u0_\d+$")

    def test_prune_orphan_state_removes_dead_convs_and_keeps_live_ones(self) -> None:
        live = [{"name": "w1", "acct": 4, "convId": "live123", "project": "zed"}]
        st = {
            "convs": {"4:live123": {"kind": "LIVE"}, "0:dead999": {"kind": "DONE_ACKED"}},
            "acked": {"4:live123": "r1", "0:dead999": "r0"},
            "retry": {"0:dead999": {"attempts": 3}},
        }
        pruned = bstate.prune_orphan_state(st, live)
        self.assertEqual(pruned, {"convs": 1, "acked": 1, "other": 1})
        self.assertEqual(list(st["convs"].keys()), ["4:live123"])
        self.assertEqual(list(st["acked"].keys()), ["4:live123"])
        self.assertEqual(st["retry"], {})

    def test_prune_stale_active_workers_deletes_expired_terminal_and_dead_colab(self) -> None:
        now = 20000
        raw = {
            "colab:gemini0:old_vm": {"service": "colab", "profile": "gemini0", "session": "old_vm", "kind": "DONE", "updatedTs": now - 10},
            "colab:gemini0:live_vm": {"service": "colab", "profile": "gemini0", "session": "live_vm", "kind": "DONE", "updatedTs": now - 10},
            "agy:gemini0": {"service": "agy", "profile": "gemini0", "kind": "DONE", "updatedTs": now - 2000},
            "agy:gemini1": {"service": "agy", "profile": "gemini1", "kind": "ERROR", "updatedTs": now - 100},
        }
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / "active_resource_workers.json"
            f.write_text(json.dumps(raw), encoding="utf-8")
            with mock.patch.object(rprof, "ACTIVE_WORKERS_FILE", f):
                cnt = rprof.prune_stale_active_workers(live_colab_sessions={("gemini0", "live_vm")}, now_ts=now, terminal_ttl_secs=900)
                after = json.loads(f.read_text(encoding="utf-8"))
        self.assertEqual(cnt, 2)
        self.assertNotIn("colab:gemini0:old_vm", after)
        self.assertNotIn("agy:gemini0", after)
        self.assertIn("colab:gemini0:live_vm", after)
        self.assertIn("agy:gemini1", after)

    def test_ephemeral_wipe_reapable_handles_empty_clean_phrase_and_timeout(self) -> None:
        self.assertTrue(bwatch.is_ephemeral_wipe_reapable({"kind": "DONE_EMPTY"}))
        self.assertTrue(bwatch.is_ephemeral_wipe_reapable({"kind": "GAVE_UP"}))
        self.assertTrue(bwatch.is_ephemeral_wipe_reapable({
            "kind": "DONE_WAIT", "candState": [2], "respTail": "Done! /working_dir is now clean: total 0"
        }))
        self.assertTrue(bwatch.is_ephemeral_wipe_reapable({"kind": "DONE_WAIT", "candState": [2], "ageSecs": 650}))
        self.assertFalse(bwatch.is_ephemeral_wipe_reapable({"kind": "LIVE", "candState": [1], "ageSecs": 900}))
        self.assertFalse(bwatch.is_ephemeral_wipe_reapable({"kind": "DONE_WAIT", "candState": [2], "respTail": "still checking", "ageSecs": 60}))

    def test_claim_and_start_renames_free_canonical_slot_and_restores_on_unclaim(self) -> None:
        entries = [
            {"name": "u0_1", "acct": 0, "convId": None, "project": None},
            {"name": "u0_2", "acct": 0, "convId": None, "project": None},
            {"name": "busy_w", "acct": 0, "convId": "cid_busy", "project": "zed"},
        ]
        saved: list[list[dict]] = []

        def fake_save(es: list[dict]) -> None:
            saved.append(json.loads(json.dumps(es)))
            entries[:] = es

        launched_jobs: list[tuple] = []

        def fake_prompt_batch(jobs, **kwargs):
            launched_jobs.extend(jobs)
            return [{"name": j[0]["name"], "acct": j[0]["acct"], "ok": True} for j in jobs]

        with mock.patch.object(bdisp, "load_sessions_raw", side_effect=lambda: entries), \
             mock.patch.object(bdisp, "save_sessions_raw", side_effect=fake_save), \
             mock.patch.object(bdisp, "load_state", return_value={"convs": {"0:cid_busy": {"kind": "LIVE"}}}), \
             mock.patch.object(bdisp, "backend_prompt_batch", side_effect=fake_prompt_batch):
            res = bdisp.backend_claim_and_start("zed", [
                {"acct": 0, "name": "w240_01", "text": "# Project: zed\nhello"},
                {"acct": 0, "name": "busy_w", "text": "# Project: zed\ndup"},
            ])
            # Fresh custom name renamed u0_1 -> w240_01; colliding active name refused.
            self.assertEqual(len(launched_jobs), 1)
            self.assertEqual(launched_jobs[0][0]["name"], "w240_01")
            self.assertEqual(launched_jobs[0][0]["prevSlotName"], "u0_1")
            self.assertTrue(any(r.get("name") == "w240_01" and r.get("ok") for r in res))
            self.assertTrue(any(r.get("name") == "busy_w" and r.get("error") == "no_unnamed_free_worker_available" for r in res))
            # Unclaiming a failed launch restores prevSlotName u0_1
            tok = launched_jobs[0][5]
            bdisp._unclaim_slot_if_empty(0, "w240_01", lease_token=tok)
            self.assertEqual(entries[0]["name"], "u0_1")
            self.assertNotIn("prevSlotName", entries[0])


if __name__ == "__main__":
    unittest.main()
