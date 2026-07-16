import json
from pathlib import Path

from typer.testing import CliRunner

from repo_repair_agent.cli import app

runner = CliRunner()


def test_doctor_reports_safe_defaults() -> None:
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "local ingestion: ready" in result.stdout
    assert "network: disabled by default" in result.stdout
    assert "mutation tools: not implemented" in result.stdout


def test_schema_is_valid_json_schema() -> None:
    result = runner.invoke(app, ["schema"])
    assert result.exit_code == 0
    document = json.loads(result.stdout)
    assert document["title"] == "AgentState"
    assert "phase" in document["properties"]


def test_inspect_prints_summary_and_writes_audit(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    audit = tmp_path / "audit"
    repository.mkdir()
    (repository / "main.py").write_text("answer = 42\n")

    result = runner.invoke(app, ["inspect", str(repository), "--audit-dir", str(audit)])

    assert result.exit_code == 0
    assert "Files:     1" in result.stdout
    assert "Manifest:" in result.stdout
    assert len(list(audit.glob("*.jsonl"))) == 1


def test_inspect_can_emit_json(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    (repository / "main.py").write_text("answer = 42\n")

    result = runner.invoke(
        app,
        [
            "inspect",
            str(repository),
            "--json",
            "--audit-dir",
            str(tmp_path / "audit"),
        ],
    )

    assert result.exit_code == 0
    assert json.loads(result.stdout)["phase"] == "ready"


def test_inspect_reports_safety_error_for_remote_without_opt_in() -> None:
    result = runner.invoke(app, ["inspect", "https://github.com/acme/widget"])
    assert result.exit_code == 2
    assert "Network access is disabled" in result.stderr
