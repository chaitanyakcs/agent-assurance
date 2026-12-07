import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_report(*args):
    result = subprocess.run(
        [sys.executable, str(ROOT / "experiments/configuration-drift/impact.py"), *args],
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        cwd=ROOT, check=True, text=True, capture_output=True,
    )
    return json.loads(result.stdout)


def test_real_archive_is_partitioned_by_exact_model():
    report = run_report()
    assert report["partition"] == "development"
    assert report["changed_component"] == {
        "path": "model.version", "before": "gpt-5.5", "after": "gpt-5.6-sol"
    }
    a, b = [{row["id"] for row in report["direct_evidence"][model]}
            for model in ("gpt-5.5", "gpt-5.6-sol")]
    assert len(a) == len(b) == 6
    assert not a & b
    assert [set(state["support"]) for state in report["capability_states"]] == [a, b]
    assert {row["status"] for rows in report["direct_evidence"].values() for row in rows} == {"success"}
    assert all(scenario["recipient_requalification_required"]
               for scenario in report["transfer_scenarios"].values())


def test_verifier_quarantine_follows_support_to_pinned_decision():
    report = run_report("--quarantine-task", "click-pr-3004")
    quarantine = report["verifier_quarantine"]
    assert len(quarantine["evidence_ids"]) == 4
    assert len(quarantine["affected_capability_digests"]) == 2
    affected = [item["id"] for item in report["prior_decisions"]
                if item["review_after_verifier_quarantine"]]
    assert affected == ["decision-click-pr-2935-codex-0-153-4-gpt-5-6-sol-prospective"]
    trial = report["transfer_scenarios"]["provisional_transfer"]
    assert trial["qualification_evidence"] == []
    assert len(trial["context_only_evidence"]) == 4
    assert not set(trial["context_only_evidence"]) & set(quarantine["evidence_ids"])
