"""Reproduce the Stage 1 lineage experiment from the pinned September cohort."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import yaml

from agent_assurance.comparison import configuration, fingerprint, matrix, report, verify_packages
from agent_assurance.decision_basis import capability_digest, resolve_basis

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def analyze(root, inputs, quarantined_verifier=None):
    manifest = read(root / inputs["historical_manifest"])
    if fingerprint(manifest) != inputs["manifest_digest"]:
        raise ValueError("historical manifest digest mismatch")
    verify_packages(manifest, root)
    trials = matrix(manifest)
    archived = report(manifest, read(root / inputs["bindings"]), root)
    if archived["rejected"] or archived["observed"] != len(trials):
        raise ValueError("the archived comparison cohort is incomplete")
    evidence = defaultdict(list)
    model_configs = defaultdict(dict)
    verifier_tasks = {}
    for trial in trials:
        observation = archived["observations"][trial["id"]]
        evidence[trial["model"]].append({
            "id": observation["evidence_id"],
            "task": trial["task"],
            "verifier": trial["verifier"],
            "artifact": observation["artifact"],
            "partition": trial["partition"],
            "status": observation["status"],
        })
        model_configs[trial["model"]][trial["task"]] = configuration(
            manifest, trial["task"], trial["model"], trial["arm"]
        )
        verifier_tasks.setdefault(trial["verifier"], set()).add(trial["task"])
    old, new = manifest["model_order"]
    for task in manifest["tasks"]:
        a, b = model_configs[old][task], model_configs[new][task]
        if ({key for key in a if a[key] != b[key]} != {"model"}
                or a["model"]["provider"] != b["model"]["provider"]):
            raise ValueError(f"confounded archived comparison for {task}")
    if quarantined_verifier is not None and quarantined_verifier not in verifier_tasks:
        raise ValueError("verifier digest is outside this comparison")
    invalid_ids = sorted(item["id"] for cohort in evidence.values() for item in cohort
                         if item["verifier"] == quarantined_verifier)

    states = []
    snapshots = []
    for model in (old, new):
        capability = read(root / inputs["capabilities"][model]["path"])
        digest = capability_digest(capability)
        if digest != inputs["capabilities"][model]["digest"]:
            raise ValueError(f"Capability snapshot has drifted: {model}")
        direct = set(item["id"] for item in evidence[model])
        support = capability["evaluation"]["evidence_refs"]
        if (set(support) != direct or
                capability["subject"]["configuration_digest"] != manifest["harbor_digests"]["H0"][model]):
            raise ValueError(f"Capability support or configuration drift: {model}")
        snapshots.append(capability)
        states.append({
            "model": model, "id": capability["metadata"]["id"], "digest": digest,
            "qualification": capability["qualification"],
            "support": support,
            "quarantined_support": sorted(set(support).intersection(invalid_ids)),
        })

    prior_decisions = []
    state_by_digest = {state["digest"]: state for state in states}
    for path in inputs["decisions"]:
        decision = read(root / path)
        basis = decision["capability"]
        state = state_by_digest.get(basis.get("ref_digest"))
        if state:
            resolve_basis(decision, snapshots)
        prior_decisions.append({
            "id": decision["metadata"]["id"],
            "match_status": basis["match_status"],
            "capability_digest": basis.get("ref_digest"),
            "in_comparison": state is not None,
            "review_after_verifier_quarantine": bool(state and state["quarantined_support"]),
        })

    # Historical states remain intact under every policy. Only eligibility of
    # an active configuration and the treatment of older context differ.
    return {
        "partition": manifest["partition"],
        "provenance_gaps": [
            "original raw control results unavailable",
            "exact Harbor release unavailable",
            "runtime image digest and complete native tool inventory unavailable",
        ],
        "changed_component": {
            "path": "model.version", "before": manifest["models"][old]["version"],
            "after": manifest["models"][new]["version"],
        },
        "configurations": {
            model: {
                "contexts": model_configs[model],
                "digest": fingerprint(model_configs[model]),
                "harbor_digest": manifest["harbor_digests"]["H0"][model],
            }
            for model in (old, new)
        },
        "direct_evidence": evidence,
        "capability_states": states,
        "prior_decisions": prior_decisions,
        "verifier_quarantine": {
            "verifier": quarantined_verifier, "evidence_ids": invalid_ids,
            "affected_capability_digests": [
                state["digest"] for state in states if state["quarantined_support"]
            ],
        },
        "transfer_scenarios": {
            "no_transfer": {
                "carried_evidence": [], "recipient_requalification_required": True,
                "reason": "The measured configuration digest changed.",
            },
            "full_invalidation": {
                "carried_evidence": [], "active_donor_authorization_invalidated_on_change": True,
                "recipient_requalification_required": True,
                "reason": "The prior authorization depends on the measured configuration.",
            },
            "provisional_transfer": {
                "context_only_evidence": sorted(item["id"] for item in evidence[old]
                                                if item["id"] not in invalid_ids),
                "qualification_evidence": [], "recipient_requalification_required": True,
                "reason": "Shared tasks establish development context; the recipient still needs sealed evidence.",
            },
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quarantine-task", choices=("click-pr-3004", "click-pr-3013", "click-pr-3079"))
    args = parser.parse_args()
    inputs = read(HERE / "inputs.json")
    manifest = read(ROOT / inputs["historical_manifest"])
    verifier = manifest["tasks"][args.quarantine_task]["verifier"] if args.quarantine_task else None
    print(json.dumps(analyze(ROOT, inputs, verifier), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
