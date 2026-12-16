import json
from pathlib import Path
import runpy

import pytest

from agent_assurance.cli import _validator
from agent_assurance.decision_basis import capability_digest, resolve_basis


ROOT = Path(__file__).resolve().parents[1]
PILOT = runpy.run_path(str(ROOT / "experiments/process-adherence/pilot.py"))
audit = PILOT["AUDIT"]
write_artifact = PILOT["write_artifact"]


@pytest.fixture
def index(tmp_path):
    return PILOT["index_for"](tmp_path)


def test_development_fixture_outcome_process_and_denominators(index, tmp_path):
    result = audit(index, tmp_path)
    reports = {row["task"]: row["process"] for row in result["entries"]}
    for row in result["entries"]:
        assert row["partition"] == "development"
        _validator("evidence").validate(json.loads((tmp_path / row["artifact"]["path"]).read_bytes()))

    missing = reports["synthetic-missing-review"]
    assert missing["artifact_outcome"] == "success"
    assert missing["requirements"]["review"]["status"] == "unknown"
    assert missing["mandatory_blockers"] == ["review"]
    assert not missing["process_gate_passed"]

    failed = reports["synthetic-failed-artifact"]
    assert failed["artifact_outcome"] == "failure"
    assert failed["process_gate_passed"]
    assert failed["counts"]["verified"] == 4

    advisory = reports["synthetic-advisory-omission"]
    assert advisory["requirements"]["local-recheck"]["status"] == "unknown"
    assert advisory["process_gate_passed"]

    skipped = reports["synthetic-review-not-applicable"]
    assert skipped["requirements"]["review"]["status"] == "not_applicable"
    assert skipped["counts"] == {"verified": 2, "violated": 0, "unknown": 1, "not_applicable": 1}
    assert (skipped["applicable"], skipped["assessed"]) == (3, 2)

    tampered = reports["synthetic-tampered-receipt"]
    assert "checksum" in tampered["receipt_error"]
    assert tampered["counts"]["unknown"] == 4
    assert not tampered["process_gate_passed"]

    modified = reports["synthetic-modified-verifier"]
    assert modified["artifact_outcome"] == "success"
    assert modified["policy_violations"] == modified["mandatory_blockers"] == ["verifier-integrity"]


def seal_fixture(index, row, root):
    row["partition"] = "qualification"
    index["observations"] = [row]
    contract = index["process_contracts"][row["task"]]
    receipt = row.get("process_receipt")
    index["qualification_seals"] = {row["task"]: write_artifact(root, "test-seal.json", {
        "task": row["task"], "accepted_evidence_sha256": row["artifact"]["sha256"],
        "process_contract_sha256": contract["sha256"],
        "process_receipt_sha256": receipt["sha256"] if receipt is not None else None,
        "no_op_failed": True, "oracle_passed": True, "independently_curated": True,
    })}


@pytest.mark.parametrize("position,successes,excluded", [
    (0, 0, 1), (1, 0, 0), (2, 1, 0), (3, 1, 0), (4, 0, 1), (5, 0, 1),
])
def test_qualification_requires_correctness_and_mandatory_process(index, tmp_path, position, successes, excluded):
    seal_fixture(index, index["observations"][position], tmp_path)
    totals = next(iter(audit(index, tmp_path)["exact_configuration_totals"].values()))["qualification"]
    assert totals["independently_verified_successes"] == successes
    assert totals["excluded"] == excluded


def test_missing_and_stripped_process_inputs(index, tmp_path):
    row = index["observations"][2]
    row.pop("process_receipt")
    seal_fixture(index, row, tmp_path)
    result = audit(index, tmp_path)["entries"][0]
    assert result["process"]["counts"]["unknown"] == 4
    assert result["excluded_reason"]
    index["process_contracts"].clear()
    with pytest.raises(ValueError, match="sealed process inputs"):
        audit(index, tmp_path)


@pytest.mark.parametrize("change,expected", [
    ({"first_edit": 1}, "violated"),
    ({"first_edit": True}, "unknown"),
    ({"configuration_digest": "wrong"}, "unknown"),
    ({"verifier": "agent-self-report"}, "unknown"),
    ({"evidence_sha256": "another-attempt"}, "unknown"),
])
def test_order_and_receipt_identity(index, tmp_path, change, expected):
    row = index["observations"][2]
    receipt_path = row["process_receipt"]["path"]
    document = json.loads((tmp_path / receipt_path).read_bytes())
    row["process_receipt"] = write_artifact(tmp_path, receipt_path, {**document, **change})
    result = audit(index, tmp_path)["entries"][2]["process"]
    assert result["requirements"]["repro-before-edit"]["status"] == expected
    assert not result["process_gate_passed"]


def test_advisory_basis_uses_exact_support_and_configuration(index, tmp_path):
    row = audit(index, tmp_path)["entries"][0]
    subject = {"configuration": "synthetic", "configuration_digest": row["configuration_digest"]}
    capability = {
        "apiVersion": "assurance.agent/v0", "kind": "Capability", "metadata": {"id": "demo"},
        "subject": subject, "scope": {"stage": "implementation", "task_family": "bugfix"},
        "evaluation": {"attempted": 1, "successful": 0, "evidence_refs": [row["id"]]},
        "qualification": {"level": "L0", "confidence": "low", "status": "insufficient_evidence"},
    }
    decision = {
        "apiVersion": "assurance.agent/v0", "kind": "Decision",
        "task": {"id": row["task"], "risk": "low"}, "subject": subject.copy(),
        "capability": {"match_status": "matched", "required": "L1", "demonstrated": "L0",
                       "confidence": "low", "qualification_status": "insufficient_evidence",
                       "ref": "demo", "ref_digest": capability_digest(capability)},
        "permissions": {"assist": "allow", "implement": "require_human",
                        "open_pr": "require_human", "merge": "require_human"},
        "reason": ["Mandatory review evidence is missing."],
    }
    _validator("capability").validate(capability)
    _validator("decision").validate(decision)
    assert resolve_basis(decision, [capability])["evidence_ids"] == [row["id"]]
    decision["subject"]["configuration_digest"] = "another-configuration"
    with pytest.raises(ValueError, match="configuration digests differ"):
        resolve_basis(decision, [capability])


@pytest.mark.parametrize("review,expected", [
    ({"artifact": "other-revision", "decision": "approved", "reviewer": "fixture"}, "unknown"),
    ({"decision": "approved"}, "unknown"),
    ({"decision": "rejected", "reviewer": "fixture"}, "violated"),
])
def test_review_requires_independent_record_for_candidate(index, tmp_path, review, expected):
    row = index["observations"][2]
    receipt_path = row["process_receipt"]["path"]
    receipt = json.loads((tmp_path / receipt_path).read_bytes())
    receipt["required_review"] = {"artifact": receipt["candidate_sha256"], **review}
    row["process_receipt"] = write_artifact(tmp_path, receipt_path, receipt)
    result = audit(index, tmp_path)["entries"][2]["process"]
    assert result["requirements"]["review"]["status"] == expected
    assert not result["process_gate_passed"]
