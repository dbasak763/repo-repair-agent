# repo-repair-agent

[![CI](https://github.com/dbasak763/repo-repair-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/dbasak763/repo-repair-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A safe, observable coding-and-debugging agent built from first principles. The long-term system inspects a
repository, diagnoses failures, proposes and applies bounded patches, validates the result, and measures
task success, latency, and cost. Milestone 1 delivers the trustworthy substrate: ingestion, typed state,
tool interfaces, audit records, and deny-by-default boundaries.

## Why this project

Coding agents are easy to demo and hard to trust. This project treats the harness as the product: model
calls will sit behind typed ports, each action will be policy-checked and auditable, and repair quality will
be measured against repeatable evaluation tasks.

## Milestone 1 capabilities

- deterministic local repository inventory with SHA-256 file and manifest hashes
- project profiling for languages, package managers, configuration, and test roots
- remote GitHub ingestion that reuses the proven local scanner
- explicit `--allow-network`; HTTPS GitHub allowlist; shallow, non-interactive clones
- path containment, symlink controls, file-count and byte budgets
- Pydantic v2 checkpoint state with lifecycle, tool history, latency, cost, and success metrics
- framework-neutral interfaces for repositories, commands, patches, and model clients
- append-only JSONL audit events containing concise reasoning summaries—not chain-of-thought
- strict pytest, Ruff, mypy, coverage, and GitHub Actions configuration

## Architecture

```mermaid
flowchart LR
    CLI["Typer CLI"] --> ORCH["Inspection service"]
    ORCH --> STATE["Pydantic AgentState"]
    ORCH --> PORT["RepositoryIngestor"]
    PORT --> LOCAL["Local scanner"]
    PORT --> REMOTE["GitHub adapter"]
    REMOTE -->|"opt-in shallow clone"| LOCAL
    LOCAL --> SNAP["Hashed snapshot"]
    STATE --> AUDIT["JSONL audit"]
    POLICY["SafetyPolicy"] --> CLI
    POLICY --> LOCAL
    POLICY --> REMOTE
```

See [the architecture decision record](docs/architecture.md), [scope boundary](docs/scope.md), and
[career-alignment rationale](docs/career-alignment.md).

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'

repo-repair doctor
repo-repair inspect /path/to/local/repository
repo-repair inspect /path/to/local/repository --json
```

Remote access is deliberately disabled unless the caller opts in:

```bash
repo-repair inspect https://github.com/pallets/click --allow-network
```

Each successful inspection writes one append-only event to
`.repo-repair-agent/runs/<run-id>.jsonl`. Override the location with `--audit-dir`.

## CLI

| Command | Purpose |
|---|---|
| `repo-repair doctor` | Show installed capabilities and safe defaults |
| `repo-repair inspect SOURCE` | Build a bounded, content-addressed snapshot |
| `repo-repair schema` | Export the checkpoint state as JSON Schema |

Useful inspection controls include `--max-files`, `--max-file-bytes`, `--max-total-bytes`,
`--include-hidden`, `--follow-symlinks`, and `--revision`.

## Safety model

The default policy can read bounded regular files under one selected root. It cannot access the network,
execute repository code, or modify source files. Remote ingestion requires an explicit flag and accepts
only public-style HTTPS GitHub URLs without embedded credentials. The future patch port requires an approval
token and currently has no adapter, so Milestone 1 cannot mutate a target repository.

This is defense in depth, not a claim of perfect sandboxing. Running untrusted code will require a container
or microVM boundary in a later milestone.

## Engineering roadmap

- **M1 — complete here:** scope, architecture, CLI, ingestion, state, ports, safety
- **M2:** bounded ReAct loop, provider adapters, structured tool calling, context budgeting
- **M3:** test/lint command discovery and sandboxed execution with OpenTelemetry traces
- **M4:** evidence-linked diagnosis, patch proposal, approval, apply, rollback
- **M5:** before/after validation and structured repair reports
- **M6:** SWE-bench-inspired evaluation set, replay, success/latency/cost results

LangGraph will be evaluated as an orchestration adapter after the from-scratch loop is working. That keeps
the core control flow inspectable while still demonstrating interoperability with a widely used ecosystem.

## Development

```bash
python -m pip install -e '.[dev]'
ruff check .
ruff format --check .
mypy
pytest --cov=repo_repair_agent --cov-report=term-missing
```

## License

MIT © 2026 Diwakar Basak
