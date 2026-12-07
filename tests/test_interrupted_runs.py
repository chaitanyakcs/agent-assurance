from dataclasses import replace
from pathlib import Path
import runpy

FIXTURE = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                             "experiments/interrupted-runs/fixture.py"))


def test_resume_uses_persisted_receipt_and_duplicate_is_idempotent():
    run = FIXTURE["run"]()
    receipt = FIXTURE["Event"](**run["interrupted_receipt"])
    recovery = FIXTURE["recovery"]
    assert run["recovery"]["outcome"] == "recovered"
    assert run["recovery"]["replay_safe"]
    assert run["recovery"]["repeat_commit"] is False
    assert run["transcript_only"]["outcome"] == "unknown"
    assert recovery([receipt, receipt], "", run["configuration"]) == run["recovery"]
    assert recovery([replace(receipt, key="old-work")], "", run["configuration"])["outcome"] == "unknown"
    assert recovery([receipt, replace(receipt, value="different")], "", run["configuration"])["outcome"] == "conflicting"
    changed = recovery([receipt], "", "different configuration")
    assert not changed["replay_safe"]
    assert not changed["transfer_qualified"]


def test_cancellation_is_independent_of_cleanup_and_external_effect():
    cases = FIXTURE["run"]()["scenarios"]
    assert cases["before_allocation"]["final"]["resources"]["resource-a"]["resource_seconds"] == 0
    waiting = cases["before_id_delivery"]
    assert waiting["early"]["execution"] == "cancelled"
    early, final = [waiting[phase]["resources"]["resource-a"] for phase in ("early", "final")]
    assert early["status"] == "present_at_last_check"
    assert early["resource_seconds"] is None
    assert early["confirmed_present_seconds_lower_bound"] == 2
    assert final["released_at"] == 7 and final["resource_seconds"] == 6
    assert final["release_reason"] == "expired"
    known = cases["after_id_delivery"]["final"]["resources"]["resource-a"]
    assert known["status"] == "released" and known["cleanup_owner"] == "runner"
    timeout = cases["cleanup_timeout"]
    assert timeout["early"]["effect"] == "unknown"
    assert timeout["final"]["effect"] == "committed"
    assert timeout["final"]["resources"]["resource-a"]["cleanup_owner"] == "reconciler"
    assert timeout["final"]["resources"]["resource-a"]["resource_seconds"] == 8
    gap = cases["missing_observation"]["final"]
    assert gap["resources"]["resource-a"]["status"] == "unknown"
    assert gap["cost"] is None


def test_conflicting_trace_cannot_claim_cleanup():
    events = FIXTURE["scenarios"]()["after_id_delivery"]
    conflicting = events + [replace(events[-1], kind="present_observed")]
    result = FIXTURE["observe_resources"](conflicting, 10)
    assert result["integrity"] == "conflicting"
    assert not result["resources"]
