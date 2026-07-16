"""Typed, serializable state shared across the agent boundary."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class FrozenModel(BaseModel):
    """Immutable value object that rejects unknown input."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class SourceKind(StrEnum):
    LOCAL = "local"
    GITHUB = "github"


class AgentPhase(StrEnum):
    CREATED = "created"
    INGESTING = "ingesting"
    READY = "ready"
    DIAGNOSING = "diagnosing"
    PROPOSING = "proposing"
    AWAITING_APPROVAL = "awaiting_approval"
    PATCHING = "patching"
    VALIDATING = "validating"
    COMPLETE = "complete"
    FAILED = "failed"


class ToolStatus(StrEnum):
    STARTED = "started"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    DENIED = "denied"


class RepositorySource(FrozenModel):
    kind: SourceKind
    locator: str
    revision: str | None = None


class FileEntry(FrozenModel):
    path: str
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    language: str | None = None


class SkipEntry(FrozenModel):
    path: str
    reason: str


class ProjectProfile(FrozenModel):
    languages: dict[str, int] = Field(default_factory=dict)
    config_files: tuple[str, ...] = ()
    test_roots: tuple[str, ...] = ()
    package_managers: tuple[str, ...] = ()


class RepositorySnapshot(FrozenModel):
    source: RepositorySource
    root: str
    files: tuple[FileEntry, ...]
    skipped: tuple[SkipEntry, ...] = ()
    profile: ProjectProfile = Field(default_factory=ProjectProfile)
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    captured_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def total_bytes(self) -> int:
        return sum(item.size_bytes for item in self.files)


class ToolCallRecord(FrozenModel):
    call_id: UUID = Field(default_factory=uuid4)
    tool_name: str
    status: ToolStatus
    arguments_summary: dict[str, Any] = Field(default_factory=dict)
    reasoning_summary: str = ""
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    latency_ms: float = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0, ge=0)
    error: str | None = None


class RunMetrics(FrozenModel):
    task_success: bool | None = None
    latency_ms: float = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)


class AgentState(BaseModel):
    """Checkpointable aggregate; transitions are controlled by the orchestrator."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    run_id: UUID = Field(default_factory=uuid4)
    phase: AgentPhase = AgentPhase.CREATED
    repository: RepositorySnapshot | None = None
    tool_history: list[ToolCallRecord] = Field(default_factory=list)
    metrics: RunMetrics = Field(default_factory=RunMetrics)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InspectOptions(FrozenModel):
    max_files: int = Field(default=5_000, ge=1, le=100_000)
    max_file_bytes: int = Field(default=1_000_000, ge=1)
    max_total_bytes: int = Field(default=25_000_000, ge=1)
    include_hidden: bool = False
    follow_symlinks: bool = False
    ignore_names: frozenset[str] = frozenset(
        {
            ".git",
            ".hg",
            ".svn",
            ".repo-repair-agent",
            ".venv",
            "venv",
            "node_modules",
            "dist",
            "build",
            "__pycache__",
        }
    )


def portable_path(path: Path, root: Path) -> str:
    """Return stable POSIX paths for manifests and reports."""

    return path.relative_to(root).as_posix()
