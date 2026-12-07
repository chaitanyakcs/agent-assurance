"""Resolve a Decision's immutable Capability basis from local v0 records."""

import hashlib
import json


def capability_digest(capability):
    """Fingerprint v0 Capability data independently of YAML/JSON formatting."""
    payload = json.dumps(
        capability, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def resolve_basis(decision, capabilities):
    assessment = decision["capability"]
    result = {
        "decision_id": decision.get("metadata", {}).get("id"),
        "match_status": assessment.get("match_status"),
    }
    if result["match_status"] == "none":
        return {**result, "basis_status": "none"}
    if "ref_digest" not in assessment:
        return {**result, "basis_status": "unpinned"}

    ref, digest = assessment["ref"], assessment["ref_digest"]
    versions = {
        capability_digest(document): document
        for document in capabilities
        if document.get("metadata", {}).get("id") == ref
    }
    if digest not in versions:
        raise ValueError(f"missing Capability snapshot {ref} at {digest}")

    basis = versions[digest]
    subject_digest = decision["subject"].get("configuration_digest")
    if not subject_digest or basis["subject"].get("configuration_digest") != subject_digest:
        raise ValueError("Decision and Capability configuration digests differ")
    qualification = basis["qualification"]
    for key, field in (("demonstrated", "level"), ("confidence", "confidence"),
                       ("qualification_status", "status")):
        if assessment[key] != qualification[field]:
            raise ValueError(f"Decision {key} disagrees with the pinned Capability")
    evidence = basis["evaluation"].get("evidence_refs")
    if not evidence:
        raise ValueError("pinned Capability has no explicit Evidence support set")

    successors = set()
    frontier = {digest}
    while frontier:
        frontier = {
            version for version, document in versions.items()
            if document["metadata"].get("supersedes_digest") in frontier
        } - successors - {digest}
        successors.update(frontier)

    return {
        **result,
        "basis_status": "pinned",
        "capability_id": ref,
        "capability_digest": digest,
        "configuration_digest": subject_digest,
        "qualification": qualification,
        "scope": basis["scope"],
        "evidence_ids": evidence,
        "successor_digests": sorted(successors),
        "other_version_digests": sorted(versions.keys() - successors - {digest}),
    }
