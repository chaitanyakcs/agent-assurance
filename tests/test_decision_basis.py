import json
from copy import deepcopy
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from agent_assurance.cli import app
from agent_assurance.decision_basis import capability_digest, resolve_basis

ROOT = Path(__file__).resolve().parents[1]
PRE_RUN = "experiments/capability-snapshots/click-gpt-5.6-sol-pre-2935.yaml"
POST_RUN = "experiments/click-capabilities/codex-gpt-5.6-sol-cli-0.153.4.yaml"
DECISION = "experiments/click-decisions/click-pr-2935-codex-gpt-5.6-sol.yaml"


def read(path):
    return yaml.safe_load((ROOT / path).read_text())


def test_click_decision_resolves_original_six_trial_basis_by_id():
    decision = read(DECISION)
    result = CliRunner().invoke(app, ["decision-basis", decision["metadata"]["id"]])
    assert result.exit_code == 0, result.output
    fields = json.loads(result.stdout)
    snapshot = read(PRE_RUN)
    evidence = fields["evidence_ids"]
    assert evidence == snapshot["evaluation"]["evidence_refs"]
    assert len(evidence) == 6
    assert set(evidence) <= {
        record["metadata"]["id"]
        for path in ROOT.glob("experiments/click-pr-*/evidence/*.yaml")
        if (record := read(path))["executor"].get("configuration_digest") == fields["configuration_digest"]
    }
    assert fields["qualification"] == snapshot["qualification"]
    assert fields["successor_digests"] == [capability_digest(read(POST_RUN))]


def test_later_evidence_revocation_cannot_change_the_pinned_basis():
    decision = read(DECISION)
    pre_run, post_run = read(PRE_RUN), read(POST_RUN)
    original = resolve_basis(decision, [pre_run, post_run])
    revoked = deepcopy(post_run)
    revoked["metadata"]["supersedes_digest"] = capability_digest(post_run)
    revoked["evaluation"]["evidence_refs"].pop(0)
    revoked["qualification"]["status"] = "revoked"
    updated = resolve_basis(decision, [revoked, post_run, pre_run])
    assert updated["successor_digests"] == sorted(map(capability_digest, (post_run, revoked)))
    assert updated["evidence_ids"] == original["evidence_ids"]
    assert updated["qualification"] == original["qualification"]
    with pytest.raises(ValueError, match="missing Capability snapshot"):
        resolve_basis(decision, [revoked, post_run])


def test_configuration_and_qualification_mismatches_are_errors():
    decision, snapshot = read(DECISION), read(PRE_RUN)
    decision["capability"]["demonstrated"] = "L1"
    with pytest.raises(ValueError, match="demonstrated"):
        resolve_basis(decision, [snapshot])
    decision["subject"]["configuration_digest"] = "another configuration"
    with pytest.raises(ValueError, match="configuration digests"):
        resolve_basis(decision, [snapshot])


def test_legacy_reference_is_never_guessed():
    decision = read(DECISION)
    decision["capability"].pop("ref_digest")
    result = resolve_basis(decision, [read(PRE_RUN), read(POST_RUN)])
    assert result["basis_status"] == "unpinned"
    assert "evidence_ids" not in result


def test_canonical_digest_ignores_yaml_map_order():
    capability = read(PRE_RUN)
    expected = capability_digest(capability)
    result = CliRunner().invoke(app, ["capability-digest", str(ROOT / PRE_RUN)])
    assert result.exit_code == 0
    assert result.stdout.strip() == expected
    assert expected == capability_digest(dict(reversed(list(capability.items()))))


def test_committed_decisions_have_resolvable_pins_or_explicit_no_match():
    runner = CliRunner()
    decisions = [*ROOT.glob("experiments/*/*decision*.yaml"), *ROOT.glob("experiments/click-decisions/*.yaml"),
                 ROOT / "examples/minimal/decision.yaml"]
    for path in decisions:
        result = runner.invoke(app, ["decision-basis", str(path)])
        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout)["basis_status"] in {"pinned", "none"}
