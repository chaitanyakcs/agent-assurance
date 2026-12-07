from __future__ import annotations

import json
from pathlib import Path

import typer
import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from .decision_basis import capability_digest, resolve_basis
from .experiment_cli import app as experiment_app
from .harbor import evidence_from_harbor_trial

app = typer.Typer(no_args_is_help=True, help="Agent Assurance reference CLI")
app.add_typer(experiment_app, name="experiment")

SCHEMA_NAMES = {"task", "evidence", "capability", "decision"}


def _repo_root() -> Path:
    # Editable/source installs resolve schemas from the repository. A packaged
    # schema-resource mechanism will be added if/when the CLI is published.
    return Path(__file__).resolve().parents[2]


def _schema_path(kind: str) -> Path:
    if kind not in SCHEMA_NAMES:
        raise typer.BadParameter(f"kind must be one of: {', '.join(sorted(SCHEMA_NAMES))}")
    return _repo_root() / "schemas" / f"{kind}.schema.json"


def _load_document(path: Path):
    raw = path.read_text(encoding="utf-8")
    return json.loads(raw) if path.suffix.lower() == ".json" else yaml.safe_load(raw)


def _validator(kind: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads(_schema_path(kind).read_text(encoding="utf-8")))


@app.command()
def init(path: Path = typer.Argument(Path(".agent-assurance"))) -> None:
    """Create a minimal local Agent Assurance configuration."""
    path.mkdir(parents=True, exist_ok=True)
    config = path / "config.yaml"
    policy = path / "policy.yaml"

    if not config.exists():
        config.write_text(
            "apiVersion: assurance.agent/v0\n"
            "kind: Config\n"
            "mode: observe\n"
            "evidence:\n"
            "  prefer_deterministic: true\n",
            encoding="utf-8",
        )

    if not policy.exists():
        policy.write_text(
            "# Advisory example only; v0 does not enforce policy.\n"
            "autonomy:\n"
            "  default:\n"
            "    implement: require_human\n"
            "    open_pr: require_human\n"
            "    merge: require_human\n",
            encoding="utf-8",
        )

    typer.echo(f"Initialized {path}")


@app.command()
def validate(kind: str, document: Path) -> None:
    """Validate a YAML or JSON document against one of the v0 schemas."""
    validator = _validator(kind)
    data = _load_document(document)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
    if errors:
        for error in errors:
            location = ".".join(str(p) for p in error.path) or "<root>"
            typer.echo(f"ERROR {location}: {error.message}", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"VALID {kind}: {document}")


@app.command("capability-digest")
def digest_capability(document: Path) -> None:
    """Print the canonical digest of a v0 Capability record."""
    validate_capability = _validator("capability")
    try:
        data = _load_document(document)
        validate_capability.validate(data)
        typer.echo(capability_digest(data))
    except (ValueError, OSError, yaml.YAMLError, ValidationError) as error:
        typer.echo(f"ERROR {error.message if isinstance(error, ValidationError) else error}", err=True)
        raise typer.Exit(1) from error


def _records(roots, kind, record_id):
    for root in roots:
        if not root.is_dir():
            raise ValueError(f"record directory does not exist: {root}")
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() not in {".json", ".yaml", ".yml"} or not path.is_file():
                continue
            record = _load_document(path)
            if (isinstance(record, dict) and record.get("kind") == kind
                    and (record.get("metadata") or {}).get("id") == record_id):
                yield record


@app.command("decision-basis")
def decision_basis(document: str, records: Path | None = None) -> None:
    """Resolve a Decision path or ID against local Capability records."""
    try:
        roots = [records] if records is not None else [
            _repo_root() / "examples", _repo_root() / "experiments"
        ]
        path = Path(document)
        if path.is_file():
            decision = _load_document(path)
        else:
            matches = list(_records(roots, "Decision", document))
            if not matches or any(record != matches[0] for record in matches):
                raise ValueError(f"expected one Decision for ID {document}")
            decision = matches[0]
        _validator("decision").validate(decision)
        capabilities = []
        if "ref_digest" in decision["capability"]:
            capabilities = list(_records(roots, "Capability", decision["capability"]["ref"]))
            validator = _validator("capability")
            for record in capabilities:
                validator.validate(record)
        typer.echo(json.dumps(resolve_basis(decision, capabilities), indent=2))
    except (ValueError, OSError, yaml.YAMLError, ValidationError) as error:
        typer.echo(f"ERROR {error.message if isinstance(error, ValidationError) else error}", err=True)
        raise typer.Exit(1) from error


@app.command("harbor-evidence")
def harbor_evidence(
    trial_result: Path,
    output: Path,
    task_id: str = typer.Option(..., help="Agent Assurance Task id."),
    evidence_id: str = typer.Option(..., help="Evidence metadata id."),
    verification_artifact: str | None = typer.Option(
        None, help="Optional verifier artifact path or URI."
    ),
    notes: str | None = typer.Option(None, help="Optional outcome note prefix."),
) -> None:
    """Convert one Harbor trial result into one v0 Evidence document."""
    evidence = evidence_from_harbor_trial(
        trial_result,
        task_id=task_id,
        evidence_id=evidence_id,
        verification_artifact=verification_artifact,
        notes=notes,
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        yaml.safe_dump(evidence, sort_keys=False),
        encoding="utf-8",
    )
    typer.echo(f"Wrote Evidence: {output}")


@app.command()
def version() -> None:
    from . import __version__

    typer.echo(__version__)


if __name__ == "__main__":
    app()
