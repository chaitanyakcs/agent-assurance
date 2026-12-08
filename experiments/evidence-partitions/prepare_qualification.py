"""Inspect a private Harbor package and emit an unsealed curator handoff."""

import argparse
import json
from pathlib import Path
import re
import tomllib

from agent_assurance.comparison import digest, fingerprint, require

from audit import INDEX, ROOT


def prepare(index, package, after):
    require(index["version"] == 1, "unknown evidence index version")
    require(package.is_dir() and not package.is_symlink(), "expected a private package directory")
    require(not package.resolve().is_relative_to(ROOT), "keep private packages outside the repository")

    sections = {"instruction.md", "task.toml", "environment", "tests", "solution"}
    require({item.name for item in package.iterdir()} == sections, "unexpected Harbor package layout")
    files = {}
    for path in sorted(package.rglob("*")):
        require(not path.is_symlink(), "private package must not contain symlinks")
        if not path.is_dir():
            require(path.is_file(), "private package must contain ordinary files")
            files[path.relative_to(package).as_posix()] = digest(path.read_bytes())

    required = {"instruction.md", "task.toml", "environment/Dockerfile", "tests/test.sh", "solution/solve.sh"}
    require(required <= files.keys(), "missing Harbor instruction, Dockerfile, test, or solution")
    metadata = tomllib.loads((package / "task.toml").read_text(encoding="utf-8"))["metadata"]
    task = metadata["agent_assurance_task_id"]
    before = metadata["pre_change_commit"]
    require(isinstance(task, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]+", task),
            "invalid private task ID")
    require(all(isinstance(revision, str) and re.fullmatch(r"[a-f0-9]{40}", revision)
                for revision in (before, after)) and before != after,
            "supply distinct full before and after commits")
    require(metadata.get("repository") and isinstance(metadata["repository"], str),
            "package metadata must identify the repository")
    require(metadata.get("historical_outcome", after) == after,
            "package metadata and after commit disagree")
    excluded = (set(index["contaminated_tasks"]) | set(index["quarantined_tasks"])
                | set(index["qualification_seals"]))
    excluded.update(row["task"] for row in index["observations"])
    for group in ("qualification_candidates", "transfer_candidates"):
        for row in index[group]:
            excluded.add(row["task"])
            revisions = {row.get("before"), row.get("after")}
            require(not revisions.intersection((before, after)), "revision has been used in public screening")
    require(task not in excluded, "task is already known to the public evidence index")

    return {
        "status": "pending_independent_controls",
        "task": task,
        "repository": metadata["repository"],
        "before": before,
        "after": after,
        "package_sha256": fingerprint(files),
        "instruction_sha256": files["instruction.md"],
        "environment_sha256": fingerprint({name: files[name] for name in files
                                            if name.startswith("environment/")}),
        "verifier_sha256": fingerprint({name: files[name] for name in files if name.startswith("tests/")}),
        "solution_sha256": fingerprint({name: files[name] for name in files if name.startswith("solution/")}),
        "index_sha256": fingerprint(index),
        "required_controls": {"no_op_reward": 0, "oracle_reward": 1},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--after", required=True, help="Full independently curated after commit")
    parser.add_argument("--index", type=Path, default=INDEX)
    args = parser.parse_args()
    try:
        handoff = prepare(json.loads(args.index.read_text(encoding="utf-8")), args.package, args.after)
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(handoff, indent=2))


if __name__ == "__main__":
    main()
