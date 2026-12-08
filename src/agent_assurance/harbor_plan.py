"""Prepare Harbor 0.22.0 job inputs for the Click harness pilot."""

from .comparison import digest, fingerprint, matrix, require, verify_packages

COMPONENT_FILES = {"click-context": "context.md", "public-feedback": "feedback.md"}
PILOT = "sha256:84a3ba1727fb7ee76534b1a3deec4ded9bee994708f4c933d98997577418c5d0"


def plan(manifest, root):
    require(fingerprint(manifest) == PILOT, "Harbor job planning requires the frozen Click pilot")
    verify_packages(manifest, root)
    component_dir = root / "experiments/harness-evolution"
    instructions = {}
    for name, filename in COMPONENT_FILES.items():
        raw = (component_dir / filename).read_bytes()
        require(digest(raw) == manifest["components"][name]["digest"],
                f"{name}: intervention contents have drifted")
        instructions[name] = raw.decode("utf-8")

    common = manifest["common"]
    jobs = []
    for trial in matrix(manifest):
        arm = trial["arm"]
        components = manifest["arms"][arm]
        missing = [name for name in components if name not in instructions]
        if missing:
            jobs.append({**trial, "unsupported_components": missing})
            continue

        model = manifest["models"][trial["model"]]
        jobs.append({
            **trial,
            "harbor_job_inputs": {
                "job_name": f"aa-{trial['id'].removeprefix('sha256:')}",
                "tasks": [{"path": manifest["tasks"][trial["task"]]["path"]}],
                "agents": [{
                    "name": common["agent"],
                    "model_name": f"{model['provider']}/{model['version']}",
                    "kwargs": {"version": common["agent_version"], "reasoning_effort": common["reasoning"]},
                }],
                "n_attempts": 1,
                "n_concurrent_trials": 1,
                "retry": {"max_retries": 0},
                "extra_instructions": [instructions[name] for name in components],
            },
        })
    return {
        "manifest": PILOT,
        "runner": "harbor==0.22.0",
        "execution_environment": common["environment"],
        "required_permissions": common["permissions"],
        "required_budgets": common["budgets"],
        "required_controls": common["controls"],
        "trials": jobs,
    }
