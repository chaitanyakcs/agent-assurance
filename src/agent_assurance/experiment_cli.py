"""Commands for the offline harness comparison workflow."""

import json
from pathlib import Path

import typer

from .comparison import fingerprint, markdown, matrix, report, verify_packages
from .harbor_plan import plan

app = typer.Typer(no_args_is_help=True, help="Plan and compare offline Harbor experiments.")


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _emit(value):
    typer.echo(json.dumps(value, indent=2, allow_nan=False))


def _run(operation):
    try:
        operation()
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as error:
        typer.echo(f"ERROR: {error}", err=True)
        raise typer.Exit(1) from error


@app.command("validate")
def validate_manifest(manifest: Path, root: Path = Path(".")):
    """Validate a manifest and check the pinned task and verifier packages."""
    def run():
        document = _load(manifest)
        trials = matrix(document)
        verify_packages(document, root)
        _emit({"manifest": fingerprint(document), "planned": len(trials)})

    _run(run)


@app.command("matrix")
def dry_run(manifest: Path):
    """Print trial IDs and fingerprints without running Harbor."""
    _run(lambda: _emit(matrix(_load(manifest))))


@app.command("harbor-plan")
def harbor_plan(manifest: Path, root: Path = Path(".")):
    """Print frozen Click pilot job inputs and execution prerequisites."""
    _run(lambda: _emit(plan(_load(manifest), root)))


@app.command("compare")
def compare(manifest: Path, evidence: Path, root: Path = Path("."),
            as_markdown: bool = typer.Option(False, "--markdown")):
    """Compare trial bindings and checksum-verified artifacts."""
    def run():
        document = _load(manifest)
        verify_packages(document, root)
        result = report(document, _load(evidence), root)
        if as_markdown:
            typer.echo(markdown(result))
        else:
            _emit(result)
        if result["rejected"]:
            raise typer.Exit(1)

    _run(run)
