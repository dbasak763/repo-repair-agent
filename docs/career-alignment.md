# Career alignment and stack rationale

This stack was chosen from recurring requirements in current applied-AI and agent-engineering roles, not
from a desire to maximize dependency count.

| Hiring signal | Evidence in this project |
|---|---|
| Production Python and backend design | Python 3.11+, strict typing, ports and adapters, installable CLI |
| Agent harnesses built from first principles | Explicit lifecycle, tool ports, state transitions, and audit events |
| Tool/function calling and MCP awareness | JSON-schema-exportable state and framework-neutral tool interfaces |
| Evaluation-driven development | Success, latency, cost fields and deterministic snapshots ready for replay |
| Observability and debugging | Structured JSONL events; optional OpenTelemetry dependency group |
| Safety and reliability | Deny-by-default network/mutations, path containment, budgets, isolated cloning |
| Framework interoperability | Core has no orchestration dependency; a LangGraph adapter is planned after the loop |
| CI/CD and engineering rigor | Ruff, strict mypy, pytest, coverage gate, GitHub Actions |

## Why these technologies

- **Typer** exposes typed CLI contracts and gives the project a polished developer-tool interface.
- **Pydantic v2** supplies strict structured state, validation, JSON Schema, and checkpoint serialization—the
  same primitives required for reliable model outputs and tool calls.
- **Protocols and ports** make model providers, command runners, patchers, and orchestration frameworks
  replaceable and independently testable.
- **JSONL plus OpenTelemetry seams** cover replayable local traces now and distributed traces later.
- **pytest, Ruff, mypy, and coverage** demonstrate production Python discipline rather than notebook-only AI.
- **GitHub Actions** makes every published change prove formatting, static typing, behavior, and coverage.

## Role-signal sources reviewed (July 2026)

- [Model AI — Founding Agent Harness Engineer](https://jobs.ashbyhq.com/modelai/ed4eda41-97a6-44ba-b134-75689109701d)
- [Planera — Senior AI Agent Engineer](https://jobs.ashbyhq.com/planera/d68c8a09-a11d-409e-85ca-5d434caf3fc8)
- [Instructure — AI Engineer, Evaluations](https://jobs.ashbyhq.com/instructure/22f68cff-1a65-4c41-a336-0cf203b0cac5)
- [BIO — AI Engineer](https://jobs.ashbyhq.com/bio/80145424-4809-46b2-99b9-8aae501be616/)
- [Codeway — Applied AI Engineer](https://jobs.ashbyhq.com/codeway/60a5c1f4-6c9b-487f-a350-9da41052f4ea)

Across these roles, the strongest repeated signals were Python, tool orchestration, evaluation, traces,
context/state management, cost and latency measurement, MCP, sandboxing, CI/CD, and the ability to ship an
end-to-end system. The project roadmap maps directly to those signals while keeping Milestone 1 honest about
what is and is not implemented.

