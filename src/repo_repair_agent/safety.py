"""Centralized safety policy for paths, URLs, commands, and mutations."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict


class SafetyViolationError(ValueError):
    """Raised before an operation crosses a configured trust boundary."""


class SafetyPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    allowed_remote_hosts: frozenset[str] = frozenset({"github.com", "www.github.com"})
    allow_network: bool = False
    allow_mutations: bool = False
    require_mutation_approval: bool = True
    command_timeout_seconds: int = 120
    allowed_read_commands: frozenset[str] = frozenset(
        {"git", "pytest", "ruff", "mypy", "python", "python3"}
    )

    def validate_local_root(self, value: Path) -> Path:
        root = value.expanduser().resolve(strict=True)
        if not root.is_dir():
            raise SafetyViolationError(f"Repository path is not a directory: {root}")
        return root

    def contain(self, root: Path, candidate: Path) -> Path:
        resolved_root = root.resolve(strict=True)
        resolved = candidate.resolve(strict=True)
        if not resolved.is_relative_to(resolved_root):
            raise SafetyViolationError(f"Path escapes repository root: {candidate}")
        return resolved

    def validate_github_url(self, value: str) -> str:
        parsed = urlparse(value)
        if not self.allow_network:
            raise SafetyViolationError(
                "Network access is disabled; pass --allow-network explicitly"
            )
        if parsed.scheme != "https":
            raise SafetyViolationError("Only HTTPS GitHub URLs are accepted")
        if parsed.username or parsed.password:
            raise SafetyViolationError("Credentials must not be embedded in repository URLs")
        if (parsed.hostname or "").lower() not in self.allowed_remote_hosts:
            raise SafetyViolationError("Remote host is not allowed")
        segments = [segment for segment in parsed.path.split("/") if segment]
        if len(segments) != 2:
            raise SafetyViolationError(
                "Expected a GitHub repository URL: https://github.com/owner/repo"
            )
        owner, repo = segments
        repo = repo.removesuffix(".git")
        if not owner or not repo or owner in {".", ".."} or repo in {".", ".."}:
            raise SafetyViolationError("Invalid GitHub owner or repository name")
        return f"https://github.com/{owner}/{repo}.git"

    def validate_command(self, argv: tuple[str, ...], *, mutates: bool = False) -> None:
        if not argv:
            raise SafetyViolationError("Empty commands are not allowed")
        executable = Path(argv[0]).name
        if executable not in self.allowed_read_commands:
            raise SafetyViolationError(f"Command is not allowlisted: {executable}")
        if mutates and not self.allow_mutations:
            raise SafetyViolationError("Mutation tools are disabled by policy")
