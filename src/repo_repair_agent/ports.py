"""Dependency-inversion ports for the agent's external capabilities."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from repo_repair_agent.models import InspectOptions, RepositorySnapshot, RepositorySource


@dataclass(frozen=True, slots=True)
class CommandResult:
    argv: tuple[str, ...]
    exit_code: int
    stdout: str
    stderr: str
    latency_ms: float
    timed_out: bool = False


@dataclass(frozen=True, slots=True)
class PatchProposal:
    unified_diff: str
    summary: str
    touched_paths: tuple[str, ...]


@runtime_checkable
class RepositoryIngestor(Protocol):
    def supports(self, source: RepositorySource) -> bool: ...

    def ingest(self, source: RepositorySource, options: InspectOptions) -> RepositorySnapshot: ...


@runtime_checkable
class CommandRunner(Protocol):
    def run(self, argv: tuple[str, ...], cwd: Path, timeout_seconds: int) -> CommandResult: ...


@runtime_checkable
class PatchApplier(Protocol):
    def apply(
        self, proposal: PatchProposal, root: Path, approval_token: str
    ) -> tuple[str, ...]: ...


@runtime_checkable
class ModelClient(Protocol):
    def complete(
        self,
        messages: tuple[dict[str, Any], ...],
        tools: tuple[dict[str, Any], ...],
    ) -> Any: ...
