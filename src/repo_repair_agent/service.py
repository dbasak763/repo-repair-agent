"""Application service coordinating ports, state transitions, and telemetry."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

from repo_repair_agent.models import (
    AgentPhase,
    AgentState,
    InspectOptions,
    RepositorySource,
    RunMetrics,
    ToolCallRecord,
    ToolStatus,
)
from repo_repair_agent.ports import RepositoryIngestor


@dataclass(slots=True)
class RepositoryInspectionService:
    ingestors: tuple[RepositoryIngestor, ...]

    def inspect(
        self, source: RepositorySource, options: InspectOptions, state: AgentState | None = None
    ) -> AgentState:
        current = state or AgentState()
        current.phase = AgentPhase.INGESTING
        ingestor = next((item for item in self.ingestors if item.supports(source)), None)
        if ingestor is None:
            raise ValueError(f"No ingestor registered for source kind: {source.kind}")
        started = perf_counter()
        try:
            snapshot = ingestor.ingest(source, options)
        except Exception as exc:
            latency = (perf_counter() - started) * 1_000
            current.phase = AgentPhase.FAILED
            current.tool_history.append(
                ToolCallRecord(
                    tool_name="repository.inspect",
                    status=ToolStatus.FAILED,
                    arguments_summary={"kind": source.kind, "locator": source.locator},
                    reasoning_summary="Ingest the repository before diagnosis.",
                    latency_ms=latency,
                    error=str(exc),
                )
            )
            current.metrics = RunMetrics(latency_ms=latency, tool_calls=1, task_success=False)
            raise
        latency = (perf_counter() - started) * 1_000
        current.repository = snapshot
        current.phase = AgentPhase.READY
        current.tool_history.append(
            ToolCallRecord(
                tool_name="repository.inspect",
                status=ToolStatus.SUCCEEDED,
                arguments_summary={"kind": source.kind, "locator": source.locator},
                reasoning_summary="Establish a deterministic project snapshot before diagnosis.",
                latency_ms=latency,
            )
        )
        current.metrics = RunMetrics(latency_ms=latency, tool_calls=1, task_success=True)
        return current
