"""Command-line interface for the Milestone 1 repository inspector."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer

from repo_repair_agent import __version__
from repo_repair_agent.audit import JsonlAuditLog
from repo_repair_agent.ingestion import GitHubRepositoryIngestor, LocalRepositoryIngestor
from repo_repair_agent.models import InspectOptions, RepositorySource, SourceKind
from repo_repair_agent.safety import SafetyPolicy, SafetyViolationError
from repo_repair_agent.service import RepositoryInspectionService

app = typer.Typer(
    name="repo-repair",
    help="Safe, observable foundations for a local-first coding repair agent.",
    no_args_is_help=True,
)


def _is_github_url(value: str) -> bool:
    return value.startswith(("https://github.com/", "https://www.github.com/"))


@app.command()
def inspect(
    source: Annotated[str, typer.Argument(help="Local path or HTTPS GitHub repository URL.")],
    allow_network: Annotated[
        bool, typer.Option(help="Explicitly permit a network clone for GitHub URLs.")
    ] = False,
    revision: Annotated[
        str | None, typer.Option(help="Optional branch or tag for a remote source.")
    ] = None,
    max_files: Annotated[int, typer.Option(min=1, max=100_000)] = 5_000,
    max_file_bytes: Annotated[int, typer.Option(min=1)] = 1_000_000,
    max_total_bytes: Annotated[int, typer.Option(min=1)] = 25_000_000,
    include_hidden: Annotated[bool, typer.Option()] = False,
    follow_symlinks: Annotated[bool, typer.Option()] = False,
    json_output: Annotated[
        bool, typer.Option("--json", help="Emit the complete state as JSON.")
    ] = False,
    audit_dir: Annotated[Path, typer.Option(help="Directory for append-only run records.")] = Path(
        ".repo-repair-agent/runs"
    ),
) -> None:
    """Create a deterministic, content-addressed repository snapshot."""

    kind = SourceKind.GITHUB if _is_github_url(source) else SourceKind.LOCAL
    policy = SafetyPolicy(allow_network=allow_network)
    git_executable = shutil.which("git") or "git"
    service = RepositoryInspectionService(
        ingestors=(
            LocalRepositoryIngestor(policy),
            GitHubRepositoryIngestor(policy, git_executable=git_executable),
        )
    )
    options = InspectOptions(
        max_files=max_files,
        max_file_bytes=max_file_bytes,
        max_total_bytes=max_total_bytes,
        include_hidden=include_hidden,
        follow_symlinks=follow_symlinks,
    )
    try:
        state = service.inspect(
            RepositorySource(kind=kind, locator=source, revision=revision), options
        )
    except (SafetyViolationError, FileNotFoundError, RuntimeError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    audit = JsonlAuditLog(audit_dir / f"{state.run_id}.jsonl")
    audit.append("run.completed", state)
    if json_output:
        typer.echo(state.model_dump_json(indent=2))
        return
    snapshot = state.repository
    assert snapshot is not None
    typer.echo(f"Run:       {state.run_id}")
    typer.echo(f"Source:    {snapshot.source.kind}: {snapshot.source.locator}")
    typer.echo(f"Files:     {len(snapshot.files)} ({snapshot.total_bytes:,} bytes)")
    typer.echo(f"Skipped:   {len(snapshot.skipped)}")
    typer.echo(f"Languages: {json.dumps(snapshot.profile.languages, sort_keys=True)}")
    typer.echo(f"Manifest:  {snapshot.manifest_sha256}")
    typer.echo(f"Latency:   {state.metrics.latency_ms:.2f} ms")
    typer.echo(f"Audit:     {audit.path}")


@app.command()
def schema() -> None:
    """Print the checkpoint state JSON Schema for integrations and UI clients."""

    from repo_repair_agent.models import AgentState

    typer.echo(json.dumps(AgentState.model_json_schema(), indent=2, sort_keys=True))


@app.command()
def doctor() -> None:
    """Report runtime capabilities without changing the machine."""

    typer.echo(f"repo-repair-agent: {__version__}")
    typer.echo(f"python: {sys.version.split()[0]}")
    typer.echo(f"git: {shutil.which('git') or 'not found (remote ingestion unavailable)'}")
    typer.echo("local ingestion: ready")
    typer.echo("network: disabled by default")
    typer.echo("mutation tools: not implemented in Milestone 1")


if __name__ == "__main__":
    app()
