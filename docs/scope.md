# Milestone 1 scope

## In scope

- installable Python CLI with health, inspection, and schema commands
- deterministic local repository ingestion and project profiling
- opt-in ingestion of public GitHub HTTPS repositories through shallow isolated clones
- immutable domain values plus checkpointable aggregate state
- framework-neutral ports for ingestion, command execution, patching, and model providers
- centralized network, path, command, resource, and mutation policy
- append-only structured audit records with latency and cost fields
- tests, static analysis configuration, and CI

## Out of scope

- LLM calls, prompt construction, planning, or autonomous loops
- running repository code, tests, or linters
- patch generation or application
- private GitHub authentication
- container or microVM sandbox execution
- evaluation dataset and benchmark results (scheduled for later two-week milestones)

The exclusions are deliberate safety gates, not missing architecture: their interfaces and state transitions
exist, but no capability is granted until its policy, approval, audit, and tests are implemented.

