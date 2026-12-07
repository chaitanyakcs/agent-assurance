import json
from copy import deepcopy
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agent_assurance.cli import app
from agent_assurance.comparison import (
    GATES,
    _contrast,
    configuration,
    digest,
    fingerprint,
    matrix,
    report,
    verify_packages,
)
from agent_assurance.harbor import _configuration_digest, _configuration_subject

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = ROOT / "experiments/harness-evolution"


def load(name):
    return json.loads((EXPERIMENT / name).read_text())


def test_pilot_matrix_and_cli_are_deterministic():
    payload = load("pilot.json")
    planned = matrix(payload)
    assert len(planned) == len({trial["id"] for trial in planned}) == 72
    assert len({trial["task"] for trial in planned}) == 3
    assert {trial["arm"] for trial in planned} == {"H0", "H1", "H2", "H4"}
    assert planned == matrix(json.loads(json.dumps(payload, sort_keys=True)))
    result = CliRunner().invoke(app, ["experiment", "matrix", str(EXPERIMENT / "pilot.json")])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == planned
    verify_packages(payload, ROOT)


@pytest.mark.parametrize("key", ["permissions", "tools", "environment", "budgets"])
def test_material_common_drift(key):
    payload = load("pilot.json")
    before = matrix(payload)[0]
    payload["common"][key] = "material change"
    assert matrix(payload)[0]["configuration"] != before["configuration"]


def test_treatment_drift_and_governance():
    payload = load("pilot.json")
    before = matrix(payload)
    payload["components"]["click-context"]["digest"] = digest(b"new context")
    after = matrix(payload)
    assert all((a["configuration"] == b["configuration"]) == (a["arm"] == "H0")
               for a, b in zip(before, after))
    task = next(iter(payload["tasks"].values()))
    task["verifier"] = digest(b"new verifier")
    assert matrix(payload)[0]["configuration"] != after[0]["configuration"]
    payload["comparisons"][0]["add"] = ["public-feedback"]
    with pytest.raises(ValueError, match="confounded"):
        matrix(payload)
    payload["common"]["controls"]["audit"] = False
    with pytest.raises(ValueError, match="governance"):
        matrix(payload)


def test_historical_evidence_is_reusable_without_promotion():
    manifest = load("historical.json")
    rows = load("historical-evidence.json")
    result = report(manifest, rows, ROOT)
    assert result["observed"] == result["planned"] == 12
    assert result["rejected"] == []
    success = result["comparisons"][0]["metrics"]["success_rate"]
    assert success["effect"] == 0 and success["unique_tasks"] == 3
    manifest["partition"] = "qualification"
    with pytest.raises(ValueError, match="development only"):
        matrix(manifest)


@pytest.fixture
def cohort(tmp_path):
    manifest = load("pilot.json")
    task = next(iter(manifest["tasks"]))
    manifest["tasks"] = {task: manifest["tasks"][task]}
    manifest["source"] = "synthetic"
    manifest["repetitions"] = 1
    manifest["arms"] = {arm: manifest["arms"][arm] for arm in ("H0", "H1")}
    manifest["comparisons"] = manifest["comparisons"][:1]
    manifest["harbor_digests"] = {arm: manifest["harbor_digests"][arm] for arm in manifest["arms"]}

    def artifact(name, raw):
        data = json.dumps(raw).encode()
        (tmp_path / name).write_bytes(data)
        return {"path": name, "sha256": digest(data)}

    checksum = manifest["tasks"][task]["harbor_checksum"]
    verifier = {"finished_at": "2026-01-01T00:00:06Z"}
    controls = {
        role: artifact(role, {
            "trial_name": role, "task_checksum": checksum,
            "verifier": {"finished_at": "2025-12-31T23:59:00Z"},
            "agent_info": {"name": role}, "verifier_result": {"rewards": {"reward": reward}},
        }) for role, reward in (("noop", 0), ("oracle", 1))
    }
    raw_results = {}
    for model in manifest["model_order"]:
        info = {"name": "codex", "version": "0.153.4",
                "model_info": {"name": model, "provider": "openai"}}
        for arm in manifest["arms"]:
            config = {"kwargs": {"reasoning_effort": "high"}}
            identity = _configuration_digest(_configuration_subject(info, info["model_info"], config))
            manifest["harbor_digests"][arm][model] = identity
            name = f"{model}-{arm}"
            raw_results[name] = {
                "task_checksum": checksum, "trial_name": name, "agent_info": info,
                "config": {"agent": config}, "verifier": verifier,
                "verifier_result": {"rewards": {"reward": 1}},
                "agent_result": {"cost_usd": 1 if arm == "H1" else 0.5},
                "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:00:08Z",
                "agent_execution": {"started_at": "2026-01-01T00:00:01Z",
                                    "finished_at": "2026-01-01T00:00:05Z"},
            }
    rows = []
    for trial in matrix(manifest):
        task, model, arm = (trial[key] for key in ("task", "model", "arm"))
        name = f"{model}-{arm}"
        rows.append({
            **{key: trial[key] for key in ("manifest", "partition", "configuration", "verifier", "task")},
            "trial": trial["id"], "evidence_id": name, "external_trial": name, "attempt": 1,
            "observed": configuration(manifest, task, model, arm), "checks": dict.fromkeys(GATES, True),
            "artifact": artifact(name, raw_results[name]), "controls": controls.copy(),
            "harbor_configuration": manifest["harbor_digests"][arm][model],
            "hidden_exposed": False, "independent": True, "delegation": "none",
        })
    return manifest, rows, raw_results, artifact


def test_reports_cost_time_governance_and_missing(cohort, tmp_path):
    manifest, rows, _, _ = cohort
    result = report(manifest, rows, tmp_path)
    assert result["observed"] == 4 and not result["rejected"]
    uplift = next(item for item in result["comparisons"] if item["kind"] == "harness uplift")
    assert uplift["recommendation"] == "candidate for retirement"
    assert uplift["metrics"]["cost_usd"]["effect"] == -0.5
    group = result["groups"][0]
    assert group["metrics"]["elapsed_seconds"]["total_known"] == 8
    assert group["metrics"]["agent_seconds"]["total_known"] == 4
    assert group["metrics"]["input_tokens"]["total_known"] is None
    rows[0]["checks"].pop("audit")
    assert report(manifest, rows, tmp_path)["comparisons"][2]["recommendation"] == "insufficient evidence"
    assert report(manifest, rows[1:], tmp_path)["observed"] == 3


@pytest.mark.parametrize("key,value", [
    ("partition", "qualification"), ("configuration", "drift"), ("verifier", "other"),
    ("attempt", 2), ("independent", False), ("hidden_exposed", True),
])
def test_invalid_lineage_is_visible(cohort, tmp_path, key, value):
    manifest, rows, _, _ = cohort
    rows[0][key] = value
    result = report(manifest, rows, tmp_path)
    assert result["observed"] == 3 and len(result["rejected"]) == 1


def test_duplicates_tampering_and_controls(cohort, tmp_path):
    manifest, rows, _, artifact = cohort
    assert len(report(manifest, rows + [deepcopy(rows[0])], tmp_path)["rejected"]) == 2
    rows[0]["controls"]["noop"] = artifact("bad-noop", {"agent_info": {"name": "oracle"}})
    (tmp_path / rows[1]["artifact"]["path"]).write_text("tampered")
    assert len(report(manifest, rows, tmp_path)["rejected"]) == 2


@pytest.mark.parametrize("disposition", ["aborted", "unsupported", "infrastructure_failure", None])
def test_incomplete_runs_stay_distinct(cohort, tmp_path, disposition):
    manifest, rows, raw, artifact = cohort
    row = rows[0]
    raw = raw[row["external_trial"]]
    raw["verifier_result"] = None
    if disposition:
        raw["exception_info"] = {"exception_type": "TestError"}
        row["disposition"] = disposition
    row["artifact"] = artifact(row["external_trial"], raw)
    group = report(manifest, rows, tmp_path)["groups"][0]
    assert group["outcomes"] == {disposition or "verifier_not_run": 1}
    assert group["valid"] == 0 and group["cost_usd_per_success"] is None


def test_failed_attempt_and_delegated_cost(cohort, tmp_path):
    manifest, rows, raw, artifact = cohort
    row = rows[0]
    raw = raw[row["external_trial"]]
    raw["verifier_result"]["rewards"]["reward"] = 0
    row["artifact"] = artifact(row["external_trial"], raw)
    row.update(delegation="separate", delegated={"cost_usd": 0.2})
    group = report(manifest, rows, tmp_path)["groups"][0]
    assert group["outcomes"] == {"failure": 1}
    assert group["metrics"]["cost_usd"]["total_known"] == pytest.approx(0.7)
    assert group["cost_usd_per_success"] is None


def test_synthetic_longitudinal_signs():
    fixture = load("synthetic-depreciation.json")
    cells = {}
    for model, (baseline, enhanced) in enumerate(zip(fixture["baseline"], fixture["with_optional_harness"])):
        for arm, rate in enumerate((baseline, enhanced)):
            for repeat in range(100):
                cells[("synthetic", repeat, model, arm)] = {
                    "status": "success" if repeat < round(rate * 100) else "failure"
                }

    def effect(conditions):
        pairs = [tuple(("synthetic", repeat, model, arm) for model, arm in conditions)
                 for repeat in range(100)]
        return _contrast(cells, pairs, ["success_rate"])["success_rate"]["effect"]

    uplift = [effect([(model, 0), (model, 1)]) for model in range(4)]
    depreciation = [effect([(m, 0), (m, 1), (m + 1, 0), (m + 1, 1)]) for m in range(3)]
    assert uplift == pytest.approx(fixture["expected_harness_uplift"])
    assert depreciation == pytest.approx(fixture["expected_depreciation"])
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})


def test_complete_and_incomplete_four_cell_interaction(cohort, tmp_path):
    manifest, rows, raw, artifact = cohort
    row = next(row for row in rows if row["external_trial"] == "gpt-5.5-H0")
    failure = raw[row["external_trial"]]
    failure["verifier_result"]["rewards"]["reward"] = 0
    row["artifact"] = artifact(row["external_trial"], failure)
    complete = report(manifest, rows, tmp_path)["comparisons"][-1]["metrics"]["success_rate"]
    incomplete = report(manifest, [other for other in rows if other is not row],
                        tmp_path)["comparisons"][-1]["metrics"]["success_rate"]
    assert complete["effect"] == -1 and complete["unique_tasks"] == 1
    assert incomplete["effect"] is None and incomplete["paired_repetitions"] == 0


@pytest.mark.parametrize("field", ["agent_version", "budgets"])
def test_rejects_incompatible_runtime_conditions(cohort, tmp_path, field):
    manifest, rows, _, _ = cohort
    rows[0]["observed"]["common"] = {**manifest["common"], field: "different"}
    assert report(manifest, rows, tmp_path)["rejected"][0]["error"].endswith("drifted")


def test_usage_attribution_and_skill_assignment_remain_separate(cohort, tmp_path):
    manifest, rows, raw, artifact = cohort
    row = rows[0]
    result = raw[row["external_trial"]]
    result["agent_result"].update(n_input_tokens=100, n_cache_tokens=50)
    row["artifact"] = artifact(row["external_trial"], result)
    trace = artifact("trace", {"fixture": "observed test trace"})
    row["skill_trace"] = {"artifact": trace, "available": True, "invoked": False}
    row["usage_attribution"] = {
        "artifact": trace, "repeated_instruction_tokens_proxy": 12, "delegated_calls": 0,
    }
    recorded = report(manifest, rows, tmp_path)["observations"][row["trial"]]
    assert recorded["arm"] == "H0"
    assert recorded["skill_trace"]["selected"] is None
    assert recorded["skill_trace"]["invoked"] is False
    assert recorded["metrics"]["cached_input_tokens"] == 50
    assert recorded["metrics"]["repeated_instruction_tokens_proxy"] == 12
    assert recorded["metrics"]["tool_schema_tokens_proxy"] is None
    assert recorded["metrics"]["cost_usd"] == 0.5


def test_followups_do_not_change_the_pilot():
    pilot = load("pilot.json")
    assert fingerprint(pilot) == "sha256:84a3ba1727fb7ee76534b1a3deec4ded9bee994708f4c933d98997577418c5d0"
    external = load("external-runtime-followup.json")
    dry = matrix(external)
    assert all("unsupported" in row for row in dry if row["arm"] == "FREEHAND")
    external_report = report(external, [], ROOT)
    assert any(item["kind"] == "model × runtime interaction" for item in external_report["comparisons"])
    assert all(item["recommendation"] is None for item in external_report["comparisons"])
    factorial = load("skill-orchestration-followup.json")
    factorial_report = report(factorial, [], ROOT)
    assert sum(item["kind"] == "component interaction" for item in factorial_report["comparisons"]) == 2
    assert factorial_report["component_registry"]["skills"]["advisories"]
