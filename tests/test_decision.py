import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = Draft202012Validator(json.loads((ROOT / "schemas/decision.schema.json").read_text()))


@pytest.fixture
def decision():
    return yaml.safe_load((ROOT / "examples/minimal/decision.yaml").read_text())


def test_attrs_and_click_encode_different_decision_bases():
    attrs = ROOT / "experiments/attrs-pr-1372/decision-gpt-5.6-sol.yaml"
    click = ROOT / "experiments/click-decisions/click-pr-2935-codex-gpt-5.6-sol.yaml"
    unmatched, weak = [yaml.safe_load(path.read_text()) for path in (attrs, click)]
    for record in (unmatched, weak):
        SCHEMA.validate(record)
    assert unmatched["capability"] == {"required": "L1", "match_status": "none"}
    assert weak["capability"]["match_status"] == "matched"
    assert weak["capability"]["demonstrated"] == "L0"
    assert weak["capability"]["qualification_status"] == "insufficient_evidence"


@pytest.mark.parametrize("status", ["valid", "stale", "revoked", "insufficient_evidence"])
def test_scope_match_and_qualification_status_are_independent(decision, status):
    decision["capability"]["qualification_status"] = status
    SCHEMA.validate(decision)
    decision["capability"]["match_status"] = "out_of_scope"
    SCHEMA.validate(decision)


@pytest.mark.parametrize("key", ["ref", "demonstrated", "confidence", "qualification_status"])
def test_explicit_matches_require_a_basis_and_none_rejects_one(decision, key):
    assessment = decision["capability"]
    value = assessment.pop(key)
    assert not SCHEMA.is_valid(decision)
    decision["capability"] = {"match_status": "none", "required": "L1", key: value}
    assert not SCHEMA.is_valid(decision)


def test_legacy_records_with_or_without_reference_still_validate(decision):
    assessment = decision["capability"]
    assessment.pop("match_status")
    assessment.pop("qualification_status")
    assessment.pop("ref_digest")
    SCHEMA.validate(decision)
    assessment.pop("ref")
    SCHEMA.validate(decision)
    assessment.pop("demonstrated")
    assert not SCHEMA.is_valid(decision)
