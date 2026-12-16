"""Replay synthetic process receipts through the Harbor Evidence partition audit."""

import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

from agent_assurance.comparison import digest
from agent_assurance.harbor import evidence_from_harbor_trial

AUDIT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "evidence-partitions/audit.py"))["audit"]


def write_artifact(root, name, document):
    raw = json.dumps(document, sort_keys=True).encode()
    (root / name).write_bytes(raw)
    return {"path": name, "sha256": digest(raw)}


def index_for(root):
    index = {
        "version": 1, "observations": [], "contaminated_tasks": [], "quarantined_tasks": {},
        "example_decisions": [], "qualification_candidates": [], "transfer_candidates": [],
        "process_contracts": {},
    }
    verifier = digest(b"synthetic protected verifier v1")
    candidate = digest(b"synthetic candidate")
    cases = (
        ("missing-review", 1, True, False, False),
        ("failed-artifact", 0, True, True, False),
        ("advisory-omission", 1, True, True, False),
        ("review-not-applicable", 1, False, False, False),
        ("tampered-receipt", 1, True, True, True),
        ("modified-verifier", 1, True, True, False),
    )
    for name, reward, review_required, approved, tamper in cases:
        task = f"synthetic-{name}"
        requirements = {
            "repro-before-edit": {"check": "reproduce_defect", "trigger": "bugfix", "classification": "mandatory"},
            "verifier-integrity": {"check": "protected_verifier", "trigger": "always", "classification": "mandatory"},
            "review": {"check": "required_review", "trigger": "review_required", "classification": "mandatory"},
            "local-recheck": {"check": "post_repair_check", "trigger": "bugfix", "classification": "advisory"},
        }
        contract = write_artifact(root, f"{name}-contract.json", {
            "version": 1, "task": task, "verifier": "synthetic-independent-collector-v1",
            "verifier_sha256": verifier, "requirements": requirements,
            "triggers": {"bugfix": True, "review_required": review_required},
        })
        index["process_contracts"][task] = contract

        trial = write_artifact(root, f"{name}-harbor.json", {
            "trial_name": name, "finished_at": "2026-12-16T00:01:00Z",
            "verifier": {"finished_at": "2026-12-16T00:00:59Z"},
            "verifier_result": {"rewards": {"reward": reward}},
            "agent_info": {"name": "fixture", "version": "1", "model_info": {"name": "synthetic"}},
        })
        identifier = f"{task}-evidence"
        document = evidence_from_harbor_trial(root / trial["path"], task_id=task, evidence_id=identifier,
                                              verification_artifact=trial["path"])
        evidence = write_artifact(root, f"{name}-evidence.json", document)

        receipt = write_artifact(root, f"{name}-receipt.json", {
            "version": 1, "evidence_id": identifier, "evidence_sha256": evidence["sha256"],
            "configuration_digest": document["executor"]["configuration_digest"],
            "contract_sha256": contract["sha256"], "verifier": "synthetic-independent-collector-v1",
            "candidate_sha256": candidate, "first_edit": 4,
            "reproduce_defect": {"sequence": 2, "result": "fail", "verifier": verifier},
            "protected_verifier": digest(b"modified verifier") if name == "modified-verifier" else verifier,
            "required_review": {"decision": "approved", "artifact": candidate, "reviewer": "fixture-reviewer"}
            if approved else None,
            "post_repair_check": {"sequence": 5, "result": "pass", "verifier": verifier}
            if name == "failed-artifact" else None,
        })
        if tamper:
            path = root / receipt["path"]
            path.write_bytes(path.read_bytes() + b"\n")
        index["observations"].append({
            "id": identifier, "task": task, "artifact": evidence, "process_receipt": receipt,
            "partition": "development",
        })
    return index


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        root = Path(directory)
        result = AUDIT(index_for(root), root)
    print(json.dumps(result, indent=2, sort_keys=True))
