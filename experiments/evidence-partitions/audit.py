"""Report archived Evidence partitions and quarantine from an external index."""

import argparse
import json
from pathlib import Path

import yaml

from agent_assurance.comparison import artifact, fingerprint, require
from agent_assurance.process_adherence import assess_process

ROOT = Path(__file__).resolve().parents[2]
INDEX = Path(__file__).with_name("index.json")
PARTITIONS = ("development", "qualification", "transfer", "operational")


def audit(index, root):
    require(index["version"] == 1, "unknown evidence index version")
    contaminated = set(index["contaminated_tasks"])
    development = {row["task"] for row in index["observations"] if row["partition"] == "development"}
    quarantine = index["quarantined_tasks"]
    totals = {}
    seen_ids = set()
    seen_digests = set()
    entries = []
    for row in index["observations"]:
        partition, reference = row["partition"], row["artifact"]
        require(partition in PARTITIONS, "unknown evidence partition")
        document = yaml.safe_load(artifact(reference, root))
        identifier = document["metadata"]["id"]
        require(document["kind"] == "Evidence" and document["task"]["id"] == row["task"]
                and identifier == row["id"], "evidence lineage mismatch")
        require(identifier not in seen_ids and reference["sha256"] not in seen_digests,
                "duplicate evidence lineage")
        seen_ids.add(identifier)
        seen_digests.add(reference["sha256"])

        contract = index.get("process_contracts", {}).get(row["task"])
        receipt = row.get("process_receipt")
        require(receipt is None or contract is not None, "process receipt requires a task contract")
        process = assess_process(contract, receipt, reference, document, root) if contract is not None else None

        if partition == "qualification":
            require(row["task"] not in contaminated | development, "qualification task leakage")
            seal = index.get("qualification_seals", {}).get(row["task"])
            require(seal is not None, "qualification requires a curated seal")
            plan = json.loads(artifact(seal, root))
            require(plan["task"] == row["task"] and plan["accepted_evidence_sha256"] == reference["sha256"]
                    and plan["no_op_failed"] is True and plan["oracle_passed"] is True
                    and plan["independently_curated"] is True,
                    "qualification release does not match independent controls")
            require(plan.get("process_contract_sha256") == (contract["sha256"] if contract is not None else None)
                    and plan.get("process_receipt_sha256") == (receipt["sha256"] if receipt is not None else None),
                    "qualification release does not match sealed process inputs")
        subject = document["executor"]
        configuration = subject.get("configuration_digest")
        bucket = configuration or f"unresolved:{identifier}"
        counters = totals.setdefault(bucket, {
            label: {"attempted": 0, "independently_verified_successes": 0,
                    "failures": 0, "abortions": 0, "excluded": 0}
            for label in PARTITIONS
        })[partition]
        outcome = document["outcome"]["status"]
        excluded = quarantine.get(row["task"])
        checks = [check["result"] for check in document["verification"] if check.get("independent") is True]
        independently_passed = "pass" in checks
        if process is not None:
            independently_passed = independently_passed and "fail" not in checks
            if partition == "qualification" and not process["process_gate_passed"]:
                excluded = excluded or "mandatory process evidence did not pass"
        counters["attempted"] += 1
        if excluded:
            counters["excluded"] += 1
        elif outcome == "aborted":
            counters["abortions"] += 1
        elif outcome == "failure":
            counters["failures"] += 1
        elif outcome == "success" and independently_passed:
            counters["independently_verified_successes"] += 1
        entries.append({
            "id": identifier, "task": row["task"], "partition": partition,
            "configuration_digest": configuration, "outcome": outcome,
            "excluded_reason": excluded, "artifact": reference,
        })

        if process is not None:
            entries[-1]["process"] = process

    decisions = {}
    for entry in index["example_decisions"]:
        decision = yaml.safe_load(artifact(entry, root))
        require(decision["kind"] == "Decision", "expected Decision record")
        decisions[decision["metadata"]["id"]] = {
            "partition_totals": totals.get(decision["subject"].get("configuration_digest")),
            "basis": decision["capability"]["match_status"],
            "required_runtime_evidence": decision.get("required_runtime_evidence", []),
        }
    return {
        "index_digest": fingerprint(index), "entries": entries,
        "exact_configuration_totals": totals, "example_decisions": decisions,
        "qualification_candidates": index["qualification_candidates"],
        "transfer_candidates": index["transfer_candidates"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=INDEX)
    args = parser.parse_args()
    print(json.dumps(audit(json.loads(args.index.read_text()), ROOT), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
