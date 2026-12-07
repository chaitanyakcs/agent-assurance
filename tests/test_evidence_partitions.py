from copy import deepcopy
import json
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = ROOT / "experiments/evidence-partitions"
AUDIT = runpy.run_path(str(EXPERIMENT / "audit.py"))["audit"]
INDEX = json.loads((EXPERIMENT / "index.json").read_text())


def test_archive_is_partitioned_and_invalid_verifier_is_excluded():
    result = AUDIT(INDEX, ROOT)
    assert len(result["entries"]) == len(list(ROOT.glob("experiments/*/evidence/*.yaml"))) == 37
    assert sum(row["partition"] == "transfer" for row in result["entries"]) == 1
    assert all(row["partition"] == "development"
               for row in result["entries"] if row["task"].startswith("click-"))
    quarantined = [row for row in result["entries"] if row["excluded_reason"]]
    assert len(quarantined) == 4
    assert {row["task"] for row in quarantined} == {"click-pr-3152"}
    for groups in result["exact_configuration_totals"].values():
        assert groups["qualification"]["attempted"] == groups["operational"]["attempted"] == 0
    assert result["example_decisions"]


def test_qualification_cannot_relabel_development_or_unsealed_evidence():
    index = deepcopy(INDEX)
    click = next(row for row in index["observations"] if row["task"] == "click-pr-3004")
    click["partition"] = "qualification"
    with pytest.raises(ValueError, match="leakage"):
        AUDIT(index, ROOT)
    click["partition"] = "development"
    attrs = next(row for row in index["observations"] if row["partition"] == "transfer")
    index["observations"] = [attrs]
    attrs["partition"] = "qualification"
    with pytest.raises(ValueError, match="curated seal"):
        AUDIT(index, ROOT)


def test_duplicate_and_tampered_evidence_are_rejected():
    index = deepcopy(INDEX)
    index["observations"].append(index["observations"][0])
    with pytest.raises(ValueError, match="duplicate"):
        AUDIT(index, ROOT)
    index["observations"].pop()
    index["observations"][0]["artifact"]["sha256"] = "changed"
    with pytest.raises(ValueError, match="checksum"):
        AUDIT(index, ROOT)
