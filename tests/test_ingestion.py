import subprocess
from pathlib import Path

import pytest

from repo_repair_agent.ingestion import GitHubRepositoryIngestor, LocalRepositoryIngestor
from repo_repair_agent.models import InspectOptions, RepositorySource, SourceKind
from repo_repair_agent.safety import SafetyPolicy


def source(root: Path) -> RepositorySource:
    return RepositorySource(kind=SourceKind.LOCAL, locator=str(root))


def test_local_ingestion_is_deterministic_and_profiles_project(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "src" / "app.py").write_text("print('hello')\n")
    (tmp_path / "tests" / "test_app.py").write_text("def test_ok(): assert True\n")
    (tmp_path / "pyproject.toml").write_text("[project]\nname='demo'\n")

    ingestor = LocalRepositoryIngestor()
    first = ingestor.ingest(source(tmp_path), InspectOptions())
    second = ingestor.ingest(source(tmp_path), InspectOptions())

    assert [item.path for item in first.files] == [
        "pyproject.toml",
        "src/app.py",
        "tests/test_app.py",
    ]
    assert first.manifest_sha256 == second.manifest_sha256
    assert first.profile.languages == {"Python": 2}
    assert first.profile.test_roots == ("tests",)
    assert first.profile.package_managers == ("Python/PEP 517",)


def test_limits_and_ignored_directories_are_recorded(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("ignored")
    (tmp_path / "big.bin").write_bytes(b"x" * 11)
    (tmp_path / "small.py").write_text("x = 1")

    snapshot = LocalRepositoryIngestor().ingest(source(tmp_path), InspectOptions(max_file_bytes=10))

    assert [item.path for item in snapshot.files] == ["small.py"]
    assert {(item.path, item.reason) for item in snapshot.skipped} == {
        (".git", "ignored"),
        ("big.bin", "file_limit"),
    }


def test_symlinks_are_not_followed_by_default(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-repair-agent.txt"
    outside.write_text("not part of repository")
    link = tmp_path / "linked.txt"
    link.symlink_to(outside)
    try:
        snapshot = LocalRepositoryIngestor().ingest(source(tmp_path), InspectOptions())
        assert not snapshot.files
        assert snapshot.skipped[0].reason == "symlink"
    finally:
        outside.unlink()


def test_followed_symlink_inside_root_is_scanned(tmp_path: Path) -> None:
    target = tmp_path / "target.py"
    target.write_text("x = 1\n")
    (tmp_path / "linked.py").symlink_to(target)
    snapshot = LocalRepositoryIngestor().ingest(
        source(tmp_path), InspectOptions(follow_symlinks=True)
    )
    assert [item.path for item in snapshot.files] == ["linked.py", "target.py"]


def test_file_count_and_total_size_limits_are_recorded(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("12345")
    (tmp_path / "b.py").write_text("67890")
    (tmp_path / "c.py").write_text("abcde")
    snapshot = LocalRepositoryIngestor().ingest(
        source(tmp_path), InspectOptions(max_files=2, max_total_bytes=6)
    )
    assert [item.path for item in snapshot.files] == ["a.py"]
    assert [item.reason for item in snapshot.skipped] == [
        "total_size_limit",
        "total_size_limit",
    ]


def test_github_ingestor_clones_then_reuses_local_scanner(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    captured: list[str] = []

    def fake_run(argv: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        captured.extend(argv)
        destination = Path(argv[-1])
        destination.mkdir()
        (destination / "main.py").write_text("answer = 42\n")
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    ingestor = GitHubRepositoryIngestor(
        SafetyPolicy(allow_network=True), git_executable="/safe/bin/git"
    )
    snapshot = ingestor.ingest(
        RepositorySource(
            kind=SourceKind.GITHUB,
            locator="https://github.com/acme/widget",
            revision="stable",
        ),
        InspectOptions(),
    )
    assert snapshot.root == "<temporary-clone>"
    assert snapshot.files[0].path == "main.py"
    assert "--depth=1" in captured
    assert captured[-2] == "https://github.com/acme/widget.git"
    assert captured[captured.index("--branch") + 1] == "stable"


def test_github_ingestor_reports_clone_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(argv: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 1, "", "repository not found")

    monkeypatch.setattr(subprocess, "run", fake_run)
    ingestor = GitHubRepositoryIngestor(SafetyPolicy(allow_network=True))
    with pytest.raises(RuntimeError, match="repository not found"):
        ingestor.ingest(
            RepositorySource(kind=SourceKind.GITHUB, locator="https://github.com/acme/missing"),
            InspectOptions(),
        )


def test_github_ingestor_reports_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(argv: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(argv, 1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    ingestor = GitHubRepositoryIngestor(SafetyPolicy(allow_network=True))
    with pytest.raises(RuntimeError, match="timed out"):
        ingestor.ingest(
            RepositorySource(kind=SourceKind.GITHUB, locator="https://github.com/acme/slow"),
            InspectOptions(),
        )
