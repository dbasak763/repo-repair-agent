from pathlib import Path

import pytest

from repo_repair_agent.safety import SafetyPolicy, SafetyViolationError


def test_local_root_must_exist(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        SafetyPolicy().validate_local_root(tmp_path / "missing")


def test_containment_rejects_escape(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    with pytest.raises(SafetyViolationError, match="escapes"):
        SafetyPolicy().contain(root, outside)


def test_github_requires_explicit_network_permission() -> None:
    with pytest.raises(SafetyViolationError, match="disabled"):
        SafetyPolicy().validate_github_url("https://github.com/acme/widget")


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/acme/widget",
        "git@github.com:acme/widget.git",
        "https://user:token@github.com/acme/widget",
        "https://gitlab.com/acme/widget",
        "https://github.com/acme/widget/issues",
    ],
)
def test_github_rejects_unsafe_or_unsupported_urls(url: str) -> None:
    with pytest.raises(SafetyViolationError):
        SafetyPolicy(allow_network=True).validate_github_url(url)


def test_github_url_is_canonicalized() -> None:
    actual = SafetyPolicy(allow_network=True).validate_github_url(
        "https://www.github.com/acme/widget"
    )
    assert actual == "https://github.com/acme/widget.git"


def test_mutating_commands_are_denied_by_default() -> None:
    with pytest.raises(SafetyViolationError, match="disabled"):
        SafetyPolicy().validate_command(("git", "apply"), mutates=True)


def test_command_policy_rejects_empty_or_unknown_commands() -> None:
    with pytest.raises(SafetyViolationError, match="Empty"):
        SafetyPolicy().validate_command(())
    with pytest.raises(SafetyViolationError, match="allowlisted"):
        SafetyPolicy().validate_command(("bash", "-c", "true"))


def test_read_command_and_approved_mutation_are_allowed() -> None:
    SafetyPolicy().validate_command(("pytest", "-q"))
    SafetyPolicy(allow_mutations=True).validate_command(("git", "apply"), mutates=True)
