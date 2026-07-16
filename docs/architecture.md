# Milestone 1 architecture

The first milestone builds the agent harness, not the model loop. Its purpose is to make every later
diagnosis and patch operate on explicit state and constrained capabilities.

```mermaid
flowchart LR
    U["User / CI"] --> CLI["Typer CLI"]
    CLI --> O["Inspection service"]
    O --> S["Typed AgentState"]
    O --> P["RepositoryIngestor port"]
    P --> L["Local ingestor"]
    P --> G["GitHub ingestor"]
    G -->|"explicit --allow-network"| T["Isolated shallow clone"]
    T --> L
    L --> M["Content-addressed manifest"]
    S --> A["Append-only JSONL audit"]
    B["SafetyPolicy"] --> CLI
    B --> L
    B --> G
    B -. "deny mutations" .-> W["Future patch tools"]
```

## Design decisions

- **Ports and adapters:** repository access, command execution, patching, and model completion are
  protocols. The agent loop can be implemented from scratch and compared with a future LangGraph adapter.
- **Local first:** both local and GitHub inputs converge on one deterministic scanner. Remote behavior adds
  transport, not a second interpretation path.
- **Checkpointable state:** Pydantic models reject unknown fields, carry a schema version, and serialize to
  JSON for replay, evaluation, or UI clients.
- **Evidence over intuition:** file hashes and a manifest hash identify the exact evidence used by a run.
- **Summary, not hidden reasoning:** audit records retain decisions, inputs, status, latency, and estimated
  cost while intentionally excluding private chain-of-thought.
- **Least privilege:** network use is opt-in; only HTTPS GitHub URLs are accepted; credentials in URLs are
  rejected; symlinks are not followed by default; resource limits are enforced; mutation ports have no
  implementation in Milestone 1.

## Trust boundaries

| Boundary | Default | Explicit expansion |
|---|---|---|
| Local filesystem | Read regular files below selected root | `--follow-symlinks`, still root-contained |
| Network | Denied | `--allow-network`, GitHub HTTPS only |
| Repository size | 5,000 files / 25 MB / 1 MB per file | CLI limits with hard file-count ceiling |
| Commands | No shell; allowlisted executable model | Later validation tool implementation |
| Mutations | Denied; no patch implementation | Later approval-token workflow |
| Secrets | Hidden files skipped; credentialed URLs denied | Explicit hidden-file inspection |

## Planned Milestone 2 seams

The `CommandRunner`, `PatchApplier`, and `ModelClient` protocols are intentionally unimplemented. Milestone 2
will add subprocess isolation, model-native structured tool calling, a bounded ReAct loop, OpenTelemetry
spans, and provider cost accounting without changing the repository snapshot contract.

