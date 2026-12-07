"""Offline experiment planning and comparison over pinned Harbor artifacts."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path
from statistics import mean

import yaml

from .harbor import (
    _configuration_digest,
    _configuration_subject,
    _parse_datetime,
)

GATES = ("authorization", "isolation", "audit", "regression", "security")
METRIC_UNITS = {
    "cost_usd": "USD", "input_tokens": "tokens", "output_tokens": "tokens",
    "cached_input_tokens": "tokens", "agent_seconds": "seconds", "elapsed_seconds": "seconds",
    "human_interventions": "count", "delegated_calls": "count", "delegated_cost_usd": "USD",
    "repeated_instruction_tokens_proxy": "tokens", "tool_schema_tokens_proxy": "tokens",
}
METRICS = tuple(METRIC_UNITS)
ATTRIBUTION_METRICS = ("delegated_calls", "delegated_cost_usd",
                       "repeated_instruction_tokens_proxy", "tool_schema_tokens_proxy")
SKILL_EVENTS = ("available", "metadata_exposed", "selected", "body_loaded", "invoked", "adhered")
ACCEPTED = {"success", "failure", "partial"}
PARTITIONS = {"development", "qualification", "transfer"}


def digest(value):
    return "sha256:" + hashlib.sha256(value).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(value):
    return isinstance(value, str) and len(value) == 71 and value.startswith("sha256:") and all(
        digit in "0123456789abcdef" for digit in value[7:]
    )


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def configuration(manifest, task_id, model_id, arm_id):
    """Material identity independent of experiment and arm display labels."""
    task = manifest["tasks"][task_id]
    return {
        "version": 1,
        "common": manifest["common"],
        "model": manifest["models"][model_id],
        "task": {key: task[key] for key in ("revision", "package", "instruction", "verifier")},
        "components": {
            key: manifest["components"][key] for key in manifest["arms"][arm_id]
        },
    }


def validate(manifest):
    require(manifest["version"] == 1 and bool(manifest["id"]), "invalid manifest identity")
    require(manifest["partition"] in PARTITIONS, "invalid evidence partition")
    require(manifest["source"] in {"harbor", "historical", "synthetic"}, "invalid source")
    require(manifest["source"] == "harbor" or manifest["partition"] == "development",
            "historical and synthetic evidence is development only")
    require(type(manifest["repetitions"]) is int and manifest["repetitions"] > 0,
            "repetitions must be a positive integer")
    common = manifest["common"]
    for field in ("runner", "agent", "agent_version", "reasoning", "tools",
                  "permissions", "environment", "budgets"):
        require(bool(common[field]), f"missing common {field}")
    require(common["controls"] == {key: True for key in GATES[:3]},
            "mandatory governance cannot be ablated")
    require(bool(manifest["tasks"]) and bool(manifest["models"]) and bool(manifest["arms"]),
            "tasks, models and arms are required")
    require(len(set(map(fingerprint, manifest["models"].values()))) == len(manifest["models"]),
            "model identities must be distinct")
    order = manifest["model_order"]
    require(len(order) == len(manifest["models"]) and set(order) == set(manifest["models"]),
            "model order must list each model once")
    for model in manifest["models"].values():
        require(set(model) == {"provider", "version"} and all(model.values()),
                "models require a provider and exact version")
    for arm, by_model in manifest["harbor_digests"].items():
        require(arm in manifest["arms"] and set(by_model) == set(order)
                and all(value is None or pinned(value) for value in by_model.values()),
                "invalid arm Harbor digest pins")
    require(set(manifest["harbor_digests"]) == set(manifest["arms"]),
            "every arm requires a Harbor digest map")
    for key, task in manifest["tasks"].items():
        require(bool(task["revision"]) and bool(task["path"]), f"{key}: missing task reference")
        require(all(pinned(task[field]) for field in ("package", "instruction", "verifier")),
                f"{key}: missing task, instruction or verifier digest")
        require(task["acceptance"] == "independent_hidden", f"{key}: verifier must be independent")
        rule = task["thresholds"]
        require(bool(rule["risk"]) and number(rule["max_success_loss"])
                and rule["max_success_loss"] <= 1 and number(rule["max_cost_increase_usd"])
                and number(rule["max_elapsed_increase_seconds"]), f"{key}: invalid thresholds")
    for component in manifest["components"].values():
        fields = {"kind", "digest", "version"}
        if component["kind"] == "runtime":
            fields.add("agent")
        require(set(component) == fields and pinned(component["digest"]) and bool(component["version"])
                and component["kind"] in {"context", "feedback", "skills", "orchestration", "runtime"},
                "optional components require a pinned identity and an eligible kind")
        if component["kind"] == "runtime":
            require(bool(component["agent"]), "external runtime needs a Harbor agent identity")
    for name, entry in manifest.get("component_registry", {}).items():
        require(name in manifest["components"]
                and all(isinstance(entry[key], str) and entry[key] for key in
                        ("hypothesis", "evidence_reference", "retest_trigger")),
                "invalid optional component registry entry")
    for arm, reason in manifest.get("unsupported_arms", {}).items():
        require(arm in manifest["arms"] and bool(reason)
                and all(pin is None for pin in manifest["harbor_digests"][arm].values()),
                "unsupported arms require an explicit reason and no Harbor pins")
    arms = manifest["arms"]
    for arm in arms.values():
        require(isinstance(arm, list) and len(arm) == len(set(arm))
                and set(arm) <= manifest["components"].keys(), "invalid arm components")
        require(sum(manifest["components"][name]["kind"] == "runtime" for name in arm) <= 1,
                "an arm can select only one external runtime")
    require(len({frozenset(arm) for arm in arms.values()}) == len(arms), "equivalent arms")
    seen = set()
    for edge in manifest["comparisons"]:
        base, treatment = edge["base"], edge["treatment"]
        require(base in arms and treatment in arms and base != treatment, "unknown comparison arms")
        added = set(arms[treatment]) - set(arms[base])
        removed = set(arms[base]) - set(arms[treatment])
        require(added == set(edge["add"]) and removed == set(edge["remove"]) and (added or removed),
                "undeclared or confounded intervention")
        require(len(added | removed) == 1 or edge.get("bundled") is True
                or (len(added) == len(removed) == 1 and all(
                    manifest["components"][item]["kind"] == "skills" for item in added | removed
                )), "multiple changes require a declared bundle or skill variant comparison")
        runtime_changes = [key for key in added | removed
                           if manifest["components"][key]["kind"] == "runtime"]
        require(not runtime_changes or len(added | removed) == 1,
                "runtime substitution must be compared separately from component changes")
        require(frozenset((base, treatment)) not in seen, "duplicate arm comparison")
        seen.add(frozenset((base, treatment)))
    for square in manifest.get("component_factorials", []):
        neither, first_only, second_only, both = (set(arms[arm]) for arm in square)
        first, second = first_only - neither, second_only - neither
        require(len(first) == len(second) == 1 and first.isdisjoint(second)
                and first_only == neither | first and second_only == neither | second
                and both == neither | first | second
                and all(manifest["components"][name]["kind"] != "runtime" for name in first | second),
                "a component factorial must vary two independent optional components")


def matrix(manifest):
    validate(manifest)
    manifest_digest = fingerprint(manifest)
    cells = [(model, arm) for arm in sorted(manifest["arms"]) for model in manifest["model_order"]]
    trials = []
    for repetition in range(1, manifest["repetitions"] + 1):
        for task_index, task in enumerate(sorted(manifest["tasks"])):
            offset = (task_index + repetition - 1) % len(cells)
            for model, arm in cells[offset:] + cells[:offset]:
                identity = {"task": task, "model": model, "arm": arm, "repetition": repetition}
                trials.append({
                    **identity, "id": fingerprint([manifest_digest, identity]),
                    "manifest": manifest_digest, "partition": manifest["partition"],
                    "configuration": fingerprint(configuration(manifest, task, model, arm)),
                    "verifier": manifest["tasks"][task]["verifier"],
                    "harbor_configuration_pinned": pinned(manifest["harbor_digests"][arm][model]),
                    **({"unsupported": manifest["unsupported_arms"][arm]}
                       if arm in manifest.get("unsupported_arms", {}) else {}),
                })
    return trials


def verify_packages(manifest, root):
    """Check source files without running Harbor or loading verifier contents into prompts."""
    for task_id, task in manifest["tasks"].items():
        package = root / task["path"]
        files = {path.relative_to(package).as_posix(): digest(path.read_bytes())
                 for path in package.rglob("*") if path.is_file()}
        require(fingerprint(files) == task["package"]
                and files.get("instruction.md") == task["instruction"]
                and fingerprint({name: sha for name, sha in files.items() if name.startswith("tests/")})
                == task["verifier"], f"{task_id}: task package or verifier has drifted")


def artifact(reference, root):
    path = root / reference["path"]
    raw = path.read_bytes()
    require(digest(raw) == reference["sha256"], f"artifact checksum mismatch: {path}")
    return raw


def _duration(phase):
    start = _parse_datetime(phase.get("started_at"))
    end = _parse_datetime(phase.get("finished_at"))
    return (end - start).total_seconds() if start is not None and end is not None else None


def _reward(raw):
    return ((raw.get("verifier_result") or {}).get("rewards") or {}).get("reward")


def _checksum(value):
    return value.removeprefix("sha256:") if isinstance(value, str) else None


def _check_controls(row, task, trial, root):
    names = set()
    for role, reward in (("noop", 0), ("oracle", 1)):
        raw = json.loads(artifact(row["controls"][role], root))
        require((raw.get("agent_info") or {}).get("name") == role
                and bool(raw.get("trial_name"))
                and bool((raw.get("verifier") or {}).get("finished_at"))
                and _checksum(raw.get("task_checksum")) == _checksum(task["harbor_checksum"])
                and raw.get("exception_info") is None and _reward(raw) == reward
                and raw.get("verifier_environment_mode") == trial.get("verifier_environment_mode"),
                f"invalid {role} verifier control")
        control_finished = _parse_datetime(raw["verifier"]["finished_at"])
        trial_started = _parse_datetime(trial.get("started_at"))
        require(trial_started is not None and 0 <= (trial_started - control_finished).total_seconds()
                <= 86_400, f"{role} control must finish within 24 hours before the trial")
        names.add(raw["trial_name"])
    require(len(names) == 2, "verifier controls reuse a run")


def _legacy(raw, trial, manifest, reference):
    """Read archived v0 Evidence under a dedicated development-only cohort."""
    document = yaml.safe_load(raw)
    task = manifest["tasks"][trial["task"]]
    # Archive membership pins the exact observed bytes and prevents relabeling repetitions.
    require(reference["sha256"] == task["archive"][trial["model"]][trial["repetition"] - 1],
            "historical evidence is outside the pinned cohort")
    executor = document["executor"]
    notes = document["outcome"].get("notes", "")
    require(f'Harbor task_checksum={task["harbor_checksum"]}.' in notes
            and f'Harbor trial_name={reference["external_trial"]}.' in notes,
            "historical task checksum or trial mismatch")
    require(document["kind"] == "Evidence" and document["task"]["id"] == trial["task"]
            and executor["configuration_digest"] == task["legacy_digests"][trial["model"]]
            and executor["model"] == manifest["models"][trial["model"]]["version"],
            "historical task or configuration drift")
    outcome = document["outcome"]
    status = outcome["status"]
    checks = document["verification"]
    expected = {"success": "pass", "failure": "fail", "partial": "warning"}
    require(status in expected and any(check.get("independent") is True
            and check["name"] == "Harbor verifier reward" and check["result"] == expected[status]
            for check in checks), "historical evidence lacks an independent result")
    metrics = {"elapsed_seconds": outcome.get("duration_seconds"), "cost_usd": outcome.get("cost")}
    for metric in ("input_tokens", "output_tokens"):
        match = re.search(rf"Harbor {metric}=(\d+)\.", notes)
        metrics[metric] = int(match[1]) if match else None
    cache = re.search(r"Harbor cache_tokens=(\d+)\.", notes)
    metrics["cached_input_tokens"] = int(cache[1]) if cache else None
    match = re.search(r"agent execution completed in ([\d.]+) seconds", notes)
    metrics["agent_seconds"] = float(match[1]) if match else None
    return reference["external_trial"], status, metrics


def _harbor(raw, row, trial, manifest, root):
    task = manifest["tasks"][trial["task"]]
    require(_checksum(raw.get("task_checksum")) == _checksum(task["harbor_checksum"])
            and bool(raw.get("trial_name")) and raw["trial_name"] == row["external_trial"],
            "Harbor task checksum or trial identity mismatch")
    require(row["observed"] == configuration(manifest, trial["task"], trial["model"], trial["arm"]),
            "observed material configuration has drifted")
    info = raw.get("agent_info") or {}
    model = info.get("model_info") or {}
    agent_config = (raw.get("config") or {}).get("agent") or {}
    subject = _configuration_subject(info, model, agent_config)
    common = manifest["common"]
    expected = manifest["models"][trial["model"]]
    runtime = next((manifest["components"][name] for name in manifest["arms"][trial["arm"]]
                    if manifest["components"][name]["kind"] == "runtime"), None)
    agent_name = runtime["agent"] if runtime else common["agent"]
    agent_version = runtime["version"] if runtime else common["agent_version"]
    if model:
        require(info.get("name") == agent_name and info.get("version") == agent_version
                and model.get("name") == expected["version"]
                and model.get("provider") == expected["provider"], "Harbor agent or model drift")
    actual_digest = _configuration_digest(subject)
    require(actual_digest == row["harbor_configuration"], "Harbor configuration digest mismatch")
    if model and raw.get("exception_info") is None:
        expected_digest = manifest["harbor_digests"][trial["arm"]][trial["model"]]
        require(pinned(expected_digest) and actual_digest == expected_digest,
                "unavailable arm or pinned Harbor configuration drift")
    reason = row.get("disposition")
    if reason is not None:
        require(reason in {"unsupported", "infrastructure_failure", "aborted"}
                and (raw.get("exception_info") is not None or not model)
                and _reward(raw) in (None, 0), "invalid run disposition")
        status = reason
    elif raw.get("exception_info") is not None:
        status = "aborted"
    elif (not model or not (raw.get("verifier") or {}).get("finished_at")
          or not number(_reward(raw)) or _reward(raw) > 1):
        status = "verifier_not_run"
    else:
        require(row["independent"] is True and row["hidden_exposed"] is False,
                "acceptance verifier must be independent and hidden")
        _check_controls(row, task, raw, root)
        reward = _reward(raw)
        status = "success" if reward == 1 else "failure" if reward == 0 else "partial"
    agent = raw.get("agent_result") or {}
    metrics = {
        "cost_usd": agent.get("cost_usd"),
        "input_tokens": agent.get("n_input_tokens"),
        "output_tokens": agent.get("n_output_tokens"),
        "cached_input_tokens": agent.get("n_cache_tokens"),
        "agent_seconds": _duration(raw.get("agent_execution") or {}),
        "elapsed_seconds": _duration(raw),
        "human_interventions": row.get("human_interventions"),
    }
    # Harbor does not guarantee parent totals include delegated work.
    delegation = row.get("delegation")
    require(delegation in {None, "included", "none", "separate"}, "invalid delegation accounting")
    totals = ("cost_usd", "input_tokens", "output_tokens", "cached_input_tokens")
    if delegation == "separate":
        for key in totals:
            subtotal = row.get("delegated", {}).get(key)
            metrics[key] = metrics[key] + subtotal if number(metrics[key]) and number(subtotal) else None
    elif delegation is None:
        for key in totals:
            metrics[key] = None
    attribution = row.get("usage_attribution", {})
    if attribution:
        artifact(attribution["artifact"], root)
        require(set(attribution) <= set(ATTRIBUTION_METRICS) | {"artifact"},
                "unknown usage attribution field")
        metrics.update({key: attribution.get(key) for key in ATTRIBUTION_METRICS})
    return raw["trial_name"], status, metrics


def _skill_trace(row, root):
    trace = row.get("skill_trace")
    if trace is None:
        return dict.fromkeys(SKILL_EVENTS)
    artifact(trace["artifact"], root)
    require(set(trace) <= set(SKILL_EVENTS) | {"artifact"}
            and all(trace.get(key) is None or type(trace[key]) is bool for key in SKILL_EVENTS),
            "invalid observed skill events")
    return {**{key: trace.get(key) for key in SKILL_EVENTS}, "artifact": trace["artifact"]}


def observations(manifest, planned, rows, root):
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
            "evidence must be a list of trial bindings")
    trials = {trial["id"]: trial for trial in planned}
    accepted, rejected = {}, []
    seen_ids = Counter(row.get("evidence_id") for row in rows)
    seen_trials = Counter(row.get("trial") for row in rows)
    seen_artifacts = Counter(row.get("artifact", {}).get("sha256") for row in rows)
    seen_external = Counter(row.get("external_trial") for row in rows)
    for row in rows:
        try:
            trial = trials[row["trial"]]
            require(bool(row["evidence_id"]) and seen_ids[row["evidence_id"]] == 1
                    and seen_trials[row["trial"]] == 1
                    and seen_artifacts[row["artifact"]["sha256"]] == 1
                    and bool(row["external_trial"]) and seen_external[row["external_trial"]] == 1,
                    "duplicate or missing trial, evidence or artifact identity")
            for key in ("manifest", "partition", "configuration", "verifier", "task"):
                require(row[key] == trial[key], f"{key} mismatch")
            require(type(row["attempt"]) is int and row["attempt"] == 1,
                    "only the predeclared first attempt is comparable")
            raw = artifact(row["artifact"], root)
            if manifest["source"] == "historical":
                external, status, metrics = _legacy(
                    raw, trial, manifest, {**row["artifact"], "external_trial": row["external_trial"]}
                )
                require(yaml.safe_load(raw)["metadata"]["id"] == row["evidence_id"],
                        "historical evidence identity mismatch")
            else:
                external, status, metrics = _harbor(json.loads(raw), row, trial, manifest, root)
            require(external == row["external_trial"], "external identity mismatch")
            require(all(value is None or number(value) for value in metrics.values()), "invalid metric")
            checks = row.get("checks", {}) if manifest["source"] != "historical" else {}
            require(set(checks) <= set(GATES) and all(type(value) is bool for value in checks.values()),
                    "invalid governance observations")
            accepted[trial["id"]] = {
                "status": status, "metrics": metrics, "checks": checks,
                "evidence_id": row["evidence_id"], "external_trial": external,
                "artifact": row["artifact"], "arm": trial["arm"],
                "skill_trace": _skill_trace(row, root) if manifest["source"] != "historical"
                else dict.fromkeys(SKILL_EVENTS),
                "usage_attribution_artifact": row.get("usage_attribution", {}).get("artifact"),
            }
        except (ValueError, KeyError, OSError, TypeError, AttributeError, yaml.YAMLError) as error:
            rejected.append({"trial": row.get("trial"), "error": str(error)})
    return accepted, rejected


def _metric(observation, metric):
    if observation is None:
        return None
    if metric == "success_rate":
        if observation["status"] in ACCEPTED:
            return int(observation["status"] == "success")
        return None
    return observation["metrics"].get(metric)


def _summarize(trials, observed):
    values = [observed[trial["id"]] for trial in trials if trial["id"] in observed]
    outcomes = Counter(value["status"] for value in values)
    successes = outcomes["success"]
    valid = sum(outcomes[status] for status in ACCEPTED)
    metrics = {}
    for metric in METRICS:
        known = [value["metrics"].get(metric) for value in values]
        known = [value for value in known if value is not None]
        metrics[metric] = {
            "known": len(known), "total_known": sum(known) if known else None,
            "mean_known": mean(known) if known else None,
        }
    cost = metrics["cost_usd"]
    return {
        "planned": len(trials), "observed": len(values), "valid": valid,
        "missing": [trial["id"] for trial in trials if trial["id"] not in observed],
        "planned_unique_tasks": len({trial["task"] for trial in trials}),
        "valid_unique_tasks": len({trial["task"] for trial in trials if trial["id"] in observed
                                   and observed[trial["id"]]["status"] in ACCEPTED}),
        "outcomes": dict(outcomes), "success_rate": successes / valid if valid else None,
        "checks": {key: dict(Counter(
            str(value["checks"].get(key)).lower() for value in values
        )) for key in GATES},
        "metrics": metrics,
        "cost_usd_per_success": cost["total_known"] / successes
        if successes and cost["known"] == len(trials) else None,
    }


def _contrast(cells, pairs, metrics):
    """Aggregate matched repetitions within each task, then weight tasks equally."""
    output = {}
    for metric in metrics:
        by_task = defaultdict(list)
        for match in pairs:
            absolute = [_metric(cells.get(key), metric) for key in match]
            if any(value is None for value in absolute):
                continue
            direction = 1 if metric == "success_rate" else -1
            effect = absolute[1] - absolute[0]
            if len(absolute) == 4:
                effect = (absolute[3] - absolute[2]) - effect
            by_task[match[0][0]].append((absolute, direction * effect))
        tasks = {
            task: {"paired_repetitions": len(rows),
                   "absolute_means": [mean(column) for column in zip(*(row[0] for row in rows))],
                   "effect": mean(row[1] for row in rows)}
            for task, rows in sorted(by_task.items())
        }
        effects = [item["effect"] for item in tasks.values()]
        output[metric] = {
            "effect": mean(effects) if effects else None,
            "paired_repetitions": sum(len(rows) for rows in by_task.values()),
            "planned_pairs": len(pairs), "unique_tasks": len(effects),
            "task_effect_range": [min(effects), max(effects)] if effects else None,
            "leave_one_task_out_range": [
                min(mean(effects[:index] + effects[index + 1:]) for index in range(len(effects))),
                max(mean(effects[:index] + effects[index + 1:]) for index in range(len(effects))),
            ] if len(effects) > 1 else None,
            "tasks": tasks,
        }
    return output


def _advice(manifest, cells, pairs, candidate_index):
    if manifest["source"] == "historical" or not pairs:
        return "insufficient evidence"
    complete = []
    for pair in pairs:
        optional, candidate = (cells.get(pair[1 - candidate_index]), cells.get(pair[candidate_index]))
        if any(value is None or value["status"] not in ACCEPTED for value in (optional, candidate)):
            return "insufficient evidence"
        if any(value["checks"].get(gate) is not True
               for value in (optional, candidate) for gate in GATES):
            return "insufficient evidence"
        if any(value["metrics"].get(key) is None for value in (optional, candidate)
               for key in ("cost_usd", "elapsed_seconds")):
            return "insufficient evidence"
        complete.append((pair[0][0], optional, candidate))
    has_savings = False
    for task_id, task in manifest["tasks"].items():
        rule = task["thresholds"]
        pairs_for_task = [(optional, candidate) for key, optional, candidate in complete
                          if key == task_id]
        baseline, candidate = zip(*pairs_for_task)
        loss = mean(_metric(value, "success_rate") for value in baseline) - mean(
            _metric(value, "success_rate") for value in candidate)
        if loss > rule["max_success_loss"] or any(value["status"] != "success" for value in candidate):
            return "retain"
        for metric, ceiling in (("cost_usd", "max_cost_increase_usd"),
                                ("elapsed_seconds", "max_elapsed_increase_seconds")):
            increase = mean(value["metrics"][metric] for value in candidate) - mean(
                value["metrics"][metric] for value in baseline)
            if increase > rule[ceiling]:
                return "retain"
            has_savings |= increase < 0
    return "candidate for retirement" if has_savings else "simplify"


def report(manifest, rows, root):
    planned = matrix(manifest)
    observed, rejected = observations(manifest, planned, rows, root)
    groups = defaultdict(list)
    cells = {}
    for trial in planned:
        task, model, arm, repetition = (trial[key] for key in ("task", "model", "arm", "repetition"))
        groups[(model, arm, task)].append(trial)
        groups[(model, arm, None)].append(trial)
        if trial["id"] in observed:
            cells[(task, repetition, model, arm)] = observed[trial["id"]]
    slots = sorted({(trial["task"], trial["repetition"]) for trial in planned})
    models = manifest["model_order"]
    metrics = ("success_rate", *METRICS)
    comparisons = []

    def compare(kind, conditions, candidate_index=None, bundled=False, components=()):
        pairs = [tuple((*slot, *condition) for condition in conditions) for slot in slots]
        recommendation = None
        if candidate_index is not None:
            recommendation = _advice(manifest, cells, pairs, candidate_index)
            if bundled and recommendation == "candidate for retirement":
                recommendation = "simplify"
        comparisons.append({"kind": kind, "cells": conditions, "bundled": bundled,
                            "components": sorted(components), "metrics": _contrast(cells, pairs, metrics),
                            "recommendation": recommendation})

    for old, new in pairwise(models):
        for arm in manifest["arms"]:
            compare("model uplift", [(old, arm), (new, arm)])
    for edge in manifest["comparisons"]:
        base, treatment = edge["base"], edge["treatment"]
        bundled = edge.get("bundled", False)
        candidate = 0 if edge["add"] and not edge["remove"] else None
        if edge["remove"] and not edge["add"]:
            candidate = 1
        components = (*edge["add"], *edge["remove"])
        runtime = any(manifest["components"][key]["kind"] == "runtime" for key in components)
        for model in models:
            compare("runtime substitution" if runtime else "harness uplift",
                    [(model, base), (model, treatment)], None if runtime else candidate, bundled, components)
        for old, new in pairwise(models):
            compare("model × runtime interaction" if runtime else "depreciation",
                    [(old, base), (old, treatment), (new, base), (new, treatment)],
                    bundled=bundled, components=components)
    for square in manifest.get("component_factorials", []):
        for model in models:
            compare("component interaction", [(model, arm) for arm in square])
    return {
        "experiment": manifest["id"], "source": manifest["source"], "partition": manifest["partition"],
        "planned": len(planned), "observed": len(observed), "rejected": rejected,
        "units": {"success_rate": "fraction", **METRIC_UNITS},
        "unsupported_arms": manifest.get("unsupported_arms", {}),
        "component_registry": {
            name: {
                **entry, "version": manifest["components"][name]["version"],
                "advisories": [{"cells": comparison["cells"], "result": comparison["recommendation"]}
                               for comparison in comparisons
                               if comparison["components"] == [name] and comparison["recommendation"]],
            }
            for name, entry in manifest.get("component_registry", {}).items()
        },
        "thresholds": {task: entry["thresholds"] for task, entry in manifest["tasks"].items()},
        "verifier_quality": "archived evidence with historical control references"
        if manifest["source"] == "historical" else "independent reward with fail-before/pass-after controls",
        "observations": observed,
        "groups": [{"model": model, "arm": arm, "task": task, **_summarize(trials, observed)}
                   for (model, arm, task), trials in groups.items()],
        "comparisons": comparisons,
    }


def markdown(result):
    lines = [
        f"# {result['experiment']} ({result['source']}, {result['partition']})",
        "",
        f"{result['observed']} observed of {result['planned']} planned. "
        f"{len(result['rejected'])} rejected.",
        "",
        f"Verifier contract: {result['verifier_quality']}.",
        "",
        "Effects weight tasks equally. Task ranges and leave-one-task-out ranges describe "
        "sensitivity on this suite. Positive effects favor the treatment. Recommendations are advisory.",
        "",
        "| Model | Arm | Task | Observed / planned | Valid | Unique valid tasks | Outcomes | USD / success |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for arm, reason in result["unsupported_arms"].items():
        lines.insert(4, f"Unsupported arm {arm}: {reason}")
    for group in result["groups"]:
        outcomes = ", ".join(f"{name} {count}" for name, count in group["outcomes"].items())
        cost = group["cost_usd_per_success"]
        lines.append(f"| {group['model']} | {group['arm']} | {group['task'] or 'All'} | "
                     f"{group['observed']} / {group['planned']} | {group['valid']} | "
                     f"{group['valid_unique_tasks']} | {outcomes or 'Unknown'} | "
                     f"{'Unknown' if cost is None else format(cost, '.6g')} |")
    lines.extend(("", "## Resource and check observations", ""))
    for group in result["groups"]:
        if group["task"] is not None:
            continue
        lines.append(f"- {group['model']}/{group['arm']}")
        for metric, summary in group["metrics"].items():
            known = summary["known"]
            total = summary["total_known"]
            lines.append(f"  - {metric}: {total if total is not None else 'unknown'} "
                         f"({known}/{group['planned']} observed).")
        for gate, counts in group["checks"].items():
            lines.append(f"  - {gate}: {counts.get('true', 0)} pass, {counts.get('false', 0)} fail, "
                         f"{group['planned'] - counts.get('true', 0) - counts.get('false', 0)} unknown.")
    for comparison in result["comparisons"]:
        cells = ", ".join(f"{model}/{arm}" for model, arm in comparison["cells"])
        lines.extend(("", f"## {comparison['kind'].capitalize()} · {cells}", ""))
        if comparison["recommendation"]:
            lines.append(f"Advisory recommendation: {comparison['recommendation']}.")
        for metric, estimate in comparison["metrics"].items():
            effect = estimate["effect"]
            rendered = "unknown" if effect is None else f"{effect:+.4g}"
            lines.append(f"- {metric}: {rendered}, {estimate['paired_repetitions']}/"
                         f"{estimate['planned_pairs']} matched repetitions, "
                         f"{estimate['unique_tasks']} tasks, task effect range "
                         f"{estimate['task_effect_range'] or 'unknown'}.")
    if result["rejected"]:
        lines.extend(("", "## Rejected artifacts", ""))
        lines.extend(f"- {row['trial']}: {row['error']}" for row in result["rejected"])
    return "\n".join(lines)
