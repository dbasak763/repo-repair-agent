from pathlib import Path

import pytest

from repo_repair_agent.ingestion import LocalRepositoryIngestor
from repo_repair_agent.models import (
    AgentPhase,
    AgentState,
    InspectOptions,
    RepositorySource,
    SourceKind,
)
from repo_repair_agent.service import RepositoryInspectionService


def test_service_records_success_metrics_and_tool_summary(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("answer = 42\n")
    service = RepositoryInspectionService((LocalRepositoryIngestor(),))

    state = service.inspect(
        RepositorySource(kind=SourceKind.LOCAL, locator=str(tmp_path)), InspectOptions()
    )

    assert state.phase is AgentPhase.READY
    assert state.metrics.task_success is True
    assert state.metrics.tool_calls == 1
    assert state.tool_history[0].reasoning_summary
    assert state.repository is not None


def test_service_records_failure_state_before_propagating(tmp_path: Path) -> None:
    service = RepositoryInspectionService((LocalRepositoryIngestor(),))
    source = RepositorySource(kind=SourceKind.LOCAL, locator=str(tmp_path / "missing"))

    state = AgentState()
    with pytest.raises(FileNotFoundError):
        service.inspect(source, InspectOptions(), state)
    assert state.phase is AgentPhase.FAILED
    assert state.metrics.task_success is False
    assert state.tool_history[0].error


def test_service_rejects_unregistered_source() -> None:
    service = RepositoryInspectionService((LocalRepositoryIngestor(),))
    with pytest.raises(ValueError, match="No ingestor"):
        service.inspect(
            RepositorySource(kind=SourceKind.GITHUB, locator="https://github.com/acme/widget"),
            InspectOptions(),
        )
