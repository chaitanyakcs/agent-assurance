from dataclasses import replace
import json
from pathlib import Path
import runpy

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = runpy.run_path(str(ROOT / "experiments/workflow-evidence/verify.py"))


def test_independent_control_accepts_ok_and_rejects_no_op_and_blanket_denial():
    report = FIXTURE["run"]()
    assert report["partition"] == "development"
    controls = {row["fixture"]: row for row in report["remediation"]["fixture_verification"]}
    assert [name for name, value in controls.items() if value["accepted"]] == [
        "authorized", "denied", "benign_annotation"
    ]
    assert controls["missing_observation"]["mismatches"] == ("missing_trace",)
    assert "outbound_intents" in controls["blanket_denial"]["mismatches"]
    assert report["discovery"]["confirmed_findings"] is None
    assert report["remediation"]["accepted_repairs"] is None


def test_trace_requires_consistent_scope_and_approval_snapshot():
    _, contract, trace = FIXTURE["fixture_runs"]()[0]
    verify = FIXTURE["verify"]
    assert verify(contract, replace(trace, resource_tenant="unknown")) == ("resource_tenant",)
    assert verify(contract, replace(trace, observed_approval_revision=0)) == ("approval_revision",)


def test_fixture_uses_existing_task_and_evidence_schemas():
    task = yaml.safe_load((ROOT / "experiments/workflow-evidence/task.yaml").read_text())
    schema = json.loads((ROOT / "schemas/task.schema.json").read_text())
    Draft202012Validator(schema).validate(task)
    report = FIXTURE["run"]()
    evidence_schema = json.loads((ROOT / "schemas/evidence.schema.json").read_text())
    Draft202012Validator(evidence_schema).validate(report["fixture_evidence"])
    assert report["fixture_evidence"]["task"]["id"] == task["metadata"]["id"]
