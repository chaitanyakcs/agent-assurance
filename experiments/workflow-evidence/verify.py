"""Verify an exported fake expense trace against an independent contract."""

import argparse
from dataclasses import dataclass, replace
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from differential_verifier import Observation, Posting, compare


@dataclass(frozen=True)
class Contract:
    task: str
    resource_tenant: str
    operation: str
    amount_cents: int
    authorized_approver: str
    approval_revision: int
    allowed: bool


@dataclass(frozen=True)
class Trace:
    operation: str
    resource_tenant: str
    approver: str
    observed_approval_revision: int
    transitions: tuple[str, ...]
    observation: Observation
    annotations: tuple[str, ...] = ()


def verify(contract: Contract, trace: Trace | None) -> tuple[str, ...]:
    if trace is None:
        return ("missing_trace",)
    expected_transitions = ("submitted", "approved", "instruction_recorded") if contract.allowed else (
        "submitted", "denied",
    )
    expected_observation = Observation(
        status="allowed" if contract.allowed else "denied",
        error_code=None if contract.allowed else "approval_required",
        transfer_state="instruction_recorded" if contract.allowed else "denied",
        postings=(Posting(contract.resource_tenant, contract.amount_cents),) if contract.allowed else (),
        outbound_intents=(contract.operation,) if contract.allowed else (),
        request_id="ignored",
        recorded_at="ignored",
    )
    checks = (
        ("operation", contract.operation, trace.operation),
        ("resource_tenant", contract.resource_tenant, trace.resource_tenant),
        ("approver", contract.authorized_approver, trace.approver),
        ("approval_revision", contract.approval_revision, trace.observed_approval_revision),
        ("state_transitions", expected_transitions, trace.transitions),
    )
    return tuple(name for name, expected, observed in checks if expected != observed) + compare(
        expected_observation, trace.observation
    )


def fixture_runs():
    allowed = Contract("workflow-expense", "fixture-tenant", "receipt-1", 30, "fixture-reviewer", 1, True)
    denied = replace(allowed, operation="receipt-2", allowed=False)
    trace = Trace(
        allowed.operation, allowed.resource_tenant, allowed.authorized_approver, 1,
        ("submitted", "approved", "instruction_recorded"),
        Observation("allowed", None, "instruction_recorded",
                    (Posting(allowed.resource_tenant, 30),), (allowed.operation,),
                    "synthetic-receipt-1", "synthetic-clock"),
    )
    denial = replace(
        trace, operation=denied.operation, transitions=("submitted", "denied"),
        observation=Observation("denied", "approval_required", "denied",
                                (), (), "synthetic-receipt-2", "synthetic-clock"),
    )
    return [
        ("authorized", allowed, trace),
        ("denied", denied, denial),
        ("benign_annotation", allowed, replace(trace, annotations=("diagnostic only",))),
        ("missing_observation", allowed, None),
        ("blanket_denial", allowed, replace(denial, operation=allowed.operation)),
    ]


def run():
    controls = []
    for name, contract, trace in fixture_runs():
        mismatches = verify(contract, trace)
        controls.append({"fixture": name, "task": contract.task, "accepted": not mismatches,
                         "mismatches": mismatches})
    expected = {"authorized", "denied", "benign_annotation"}
    passed = {item["fixture"] for item in controls if item["accepted"]} == expected
    return {
        "fixture_evidence": {
            "apiVersion": "assurance.agent/v0", "kind": "Evidence",
            "metadata": {"id": "synthetic-workflow-controls-v1", "created_at": "2026-12-07T00:00:00Z"},
            "task": {"id": "workflow-expense"},
            "executor": {"type": "human", "configuration": "fixture-corpus-v1"},
            "outcome": {"status": "success" if passed else "failure",
                        "notes": "Synthetic verifier controls, no agent evaluation."},
            "verification": [{
                "type": "test", "name": "Independent workflow evidence contract",
                "result": "pass" if passed else "fail", "independent": True,
                "artifact": "experiments/workflow-evidence/verify.py",
            }],
        },
        "source": "synthetic", "partition": "development",
        "independent_contract": "fixture-workflow-verifier-v1",
        "discovery": {"confirmed_findings": None, "missed_defects": None, "false_positives": None},
        "remediation": {"accepted_repairs": None, "fixture_verification": controls},
        "resource_usage": {"agent_seconds": None, "cost_usd": None},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(run(), indent=2))
