"""Assess the process pilot from evidence gathered outside the agent workspace."""

import json
from collections import Counter

from .comparison import artifact, pinned, require


STATUSES = ("verified", "violated", "unknown", "not_applicable")


def _check(check, receipt, verifier_digest):
    if check == "protected_verifier":
        observed = receipt.get(check)
        if pinned(observed):
            return observed == verifier_digest
    elif check == "required_review":
        review = receipt.get(check)
        if (isinstance(review, dict) and review.get("artifact") == receipt["candidate_sha256"]
                and isinstance(review.get("reviewer"), str) and review["reviewer"].strip()):
            decision = review.get("decision")
            if decision in ("approved", "rejected"):
                return decision == "approved"
    else:
        # Order is assigned by the trusted runner, never inferred from agent logs.
        test, edit = receipt.get(check), receipt.get("first_edit")
        if isinstance(test, dict) and test.get("verifier") == verifier_digest:
            order, result = test.get("sequence"), test.get("result")
            if (type(order) is int and order >= 0 and type(edit) is int and edit >= 0
                    and result in ("pass", "fail")):
                if check == "reproduce_defect":
                    return result == "fail" and order < edit
                return result == "pass" and order > edit
    return None


def _load_receipt(reference, evidence, contract, identifier, configuration, verifier, root):
    if reference is None:
        return {}, None
    try:
        raw = artifact(reference, root)
    except OSError:
        return {}, "process receipt unavailable"
    except ValueError:
        return {}, "process receipt checksum mismatch"
    try:
        receipt = json.loads(raw)
    except (UnicodeError, ValueError):
        return {}, "malformed process receipt"
    expected = {
        "version": 1, "evidence_id": identifier, "evidence_sha256": evidence["sha256"],
        "contract_sha256": contract["sha256"], "configuration_digest": configuration,
        "verifier": verifier,
    }
    if (not isinstance(receipt, dict) or any(receipt.get(key) != value for key, value in expected.items())
            or not pinned(receipt.get("candidate_sha256"))):
        return {}, "independent process receipt lineage mismatch"
    return receipt, None


def assess_process(contract_ref, receipt_ref, evidence_ref, document, root):
    """Use an evaluator-owned contract and evidence index as trust roots."""
    contract = json.loads(artifact(contract_ref, root))
    identifier = document["metadata"]["id"]
    task = document["task"]["id"]
    configuration = document["executor"].get("configuration_digest")
    require(contract["version"] == 1 and contract["task"] == task, "process contract task or version mismatch")
    require(pinned(configuration) and pinned(contract["verifier_sha256"])
            and isinstance(contract["verifier"], str) and contract["verifier"].strip(),
            "process check requires pinned configuration and verifier identity")
    triggers = contract["triggers"]
    require(isinstance(triggers, dict) and all(type(value) is bool for value in triggers.values()),
            "invalid applicability triggers")
    rules = contract["requirements"]
    require(isinstance(rules, dict) and rules, "process contract requires rules")
    supported = {"protected_verifier", "required_review", "reproduce_defect", "post_repair_check"}

    receipt, receipt_error = _load_receipt(
        receipt_ref, evidence_ref, contract_ref, identifier, configuration, contract["verifier"], root
    )

    results = {}
    for rule_id, rule in rules.items():
        check, trigger, classification = rule["check"], rule["trigger"], rule["classification"]
        require(rule_id.strip() and check in supported and classification in ("mandatory", "advisory")
                and (trigger == "always" or trigger in triggers), "invalid process requirement")
        applicable = trigger == "always" or triggers[trigger]
        verdict = _check(check, receipt, contract["verifier_sha256"]) if applicable else None
        status = ("not_applicable" if not applicable else
                  {True: "verified", False: "violated", None: "unknown"}[verdict])
        results[rule_id] = {
            "classification": classification, "trigger": trigger, "status": status,
            "verifier": contract["verifier"],
            "receipt": receipt_ref if verdict is not None else None,
        }

    counts = Counter(rule["status"] for rule in results.values())
    blockers = [name for name, rule in results.items()
                if rule["classification"] == "mandatory" and rule["status"] in ("unknown", "violated")]
    return {
        "evidence_id": identifier, "configuration_digest": configuration,
        "contract": contract_ref, "receipt": receipt_ref, "receipt_error": receipt_error,
        "artifact_outcome": document["outcome"]["status"],
        "requirements": results,
        "counts": {status: counts[status] for status in STATUSES},
        "applicable": len(results) - counts["not_applicable"],
        "assessed": counts["verified"] + counts["violated"],
        "policy_violations": [name for name in blockers if results[name]["status"] == "violated"],
        "mandatory_blockers": blockers,
        "process_gate_passed": not blockers and receipt_error is None,
    }
