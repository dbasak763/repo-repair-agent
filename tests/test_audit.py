import json
from pathlib import Path

from repo_repair_agent.audit import JsonlAuditLog
from repo_repair_agent.models import AgentState


def test_audit_appends_models_and_dicts_as_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "events.jsonl"
    audit = JsonlAuditLog(path)
    state = AgentState()

    audit.append("run.started", state)
    audit.append("note", {"safe": True})

    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert records[0]["event_type"] == "run.started"
    assert records[0]["payload"]["run_id"] == str(state.run_id)
    assert records[1] == {"event_type": "note", "payload": {"safe": True}}
