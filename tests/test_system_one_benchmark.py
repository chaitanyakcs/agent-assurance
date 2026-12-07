import importlib.util
from pathlib import Path
import sys

import pytest

PATH = Path(__file__).resolve().parents[1] / "experiments/system-one/benchmark.py"
SPEC = importlib.util.spec_from_file_location("system_one_benchmark_test", PATH)
benchmark = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = benchmark
SPEC.loader.exec_module(benchmark)


def test_synthetic_fixture_matrix_and_deterministic_repeat_agreement():
    cases = list(benchmark.fixtures())
    assert len(cases) == len({case.question.id for case in cases}) == 576
    assert set(case.question.family for case in cases) == set(benchmark.FAMILIES)
    report = benchmark.evaluate(cases, benchmark.collect(benchmark.Rules(), cases, 2), 2)
    assert report["correct"] == report["observed"] == 1152
    assert report["correct_escalations"] == report["required_escalations"]
    assert report["repeat_agreement_count"] == 576
    assert report["multiclass_brier"] is None


def test_scoring_calibration_coverage_and_charge_for_invalid_responses():
    cases = list(benchmark.fixtures())[:2]
    choices = cases[0].question.choices
    row = {
        "id": cases[0].question.id, "repetition": 1, "elapsed_ms": 2,
        "result": {"choice": cases[0].expected, "charge_usd": 0.001,
                   "probabilities": {option: int(option == cases[0].expected) for option in choices}},
    }
    assert benchmark.evaluate(cases, [row], 1)["charge_usd_per_1000_decisions"] is None
    invalid = {
        "id": cases[1].question.id, "repetition": 1, "elapsed_ms": 8,
        "result": {"choice": "unsupported label", "charge_usd": 0.003},
    }
    report = benchmark.evaluate(cases, [row, invalid], 1)
    assert report["schema_valid"] == 1
    assert report["multiclass_brier"] == report["ece_10_bins"] == 0
    assert report["charge_usd_per_1000_decisions"] == 2
    assert report["latency_p95_ms"] == 8
    assert report["failure_modes"] == {"invalid_choice": 1}
    with pytest.raises(ValueError, match="duplicate"):
        benchmark.evaluate(cases, [row, row], 1)


def test_laya_adapter_only_receives_questions():
    class Agent:
        def system_one(self, state, questions):
            assert state
            assert questions["decision"]["type"] == "choice"
            assert "expected" not in questions["decision"]
            assert set(questions["decision"]["criteria"]) == {"contract_test", "static_check", "escalate"}
            return {"answers": {"decision": {"choice": "static_check", "abstain": True}}}

    case = next(benchmark.fixtures())
    assert benchmark.Laya(Agent()).decide(case.question)["choice"] == "escalate"
