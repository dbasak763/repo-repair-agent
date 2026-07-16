"""Deterministic local-first repository ingestion."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter

from repo_repair_agent.models import (
    FileEntry,
    InspectOptions,
    ProjectProfile,
    RepositorySnapshot,
    RepositorySource,
    SkipEntry,
    SourceKind,
    portable_path,
)
from repo_repair_agent.safety import SafetyPolicy, SafetyViolationError

LANGUAGES = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".cpp": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".sh": "Shell",
    ".sql": "SQL",
}

CONFIG_NAMES = frozenset(
    {
        "pyproject.toml",
        "package.json",
        "go.mod",
        "Cargo.toml",
        "pom.xml",
        "build.gradle",
        "Makefile",
        "Dockerfile",
        "docker-compose.yml",
        ".github/workflows",
    }
)
PACKAGE_MANAGERS = {
    "pyproject.toml": "Python/PEP 517",
    "uv.lock": "uv",
    "poetry.lock": "Poetry",
    "requirements.txt": "pip",
    "package-lock.json": "npm",
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "Yarn",
    "go.mod": "Go modules",
    "Cargo.lock": "Cargo",
}


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(64 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


class LocalRepositoryIngestor:
    def __init__(self, policy: SafetyPolicy | None = None) -> None:
        self.policy = policy or SafetyPolicy()

    def supports(self, source: RepositorySource) -> bool:
        return source.kind is SourceKind.LOCAL

    def ingest(self, source: RepositorySource, options: InspectOptions) -> RepositorySnapshot:
        if not self.supports(source):
            raise ValueError(f"Unsupported source kind: {source.kind}")
        root = self.policy.validate_local_root(Path(source.locator))
        return self.scan(root, source, options)

    def scan(
        self, root: Path, source: RepositorySource, options: InspectOptions
    ) -> RepositorySnapshot:
        files: list[FileEntry] = []
        skipped: list[SkipEntry] = []
        total_bytes = 0

        def walk(directory: Path) -> None:
            nonlocal total_bytes
            try:
                entries = sorted(directory.iterdir(), key=lambda item: item.name)
            except PermissionError:
                skipped.append(SkipEntry(path=portable_path(directory, root), reason="permission"))
                return
            for path in entries:
                relative = portable_path(path, root)
                if path.name in options.ignore_names:
                    skipped.append(SkipEntry(path=relative, reason="ignored"))
                    continue
                if not options.include_hidden and path.name.startswith("."):
                    skipped.append(SkipEntry(path=relative, reason="hidden"))
                    continue
                if path.is_symlink():
                    if not options.follow_symlinks:
                        skipped.append(SkipEntry(path=relative, reason="symlink"))
                        continue
                    try:
                        self.policy.contain(root, path)
                    except (SafetyViolationError, FileNotFoundError):
                        skipped.append(SkipEntry(path=relative, reason="unsafe_symlink"))
                        continue
                if path.is_dir():
                    walk(path)
                    continue
                if not path.is_file():
                    skipped.append(SkipEntry(path=relative, reason="not_regular_file"))
                    continue
                size = path.stat().st_size
                if size > options.max_file_bytes:
                    skipped.append(SkipEntry(path=relative, reason="file_limit"))
                    continue
                if len(files) >= options.max_files:
                    skipped.append(SkipEntry(path=relative, reason="file_count_limit"))
                    continue
                if total_bytes + size > options.max_total_bytes:
                    skipped.append(SkipEntry(path=relative, reason="total_size_limit"))
                    continue
                files.append(
                    FileEntry(
                        path=relative,
                        size_bytes=size,
                        sha256=_digest_file(path),
                        language=LANGUAGES.get(path.suffix.lower()),
                    )
                )
                total_bytes += size

        walk(root)
        manifest_payload = [item.model_dump(mode="json") for item in files]
        manifest = hashlib.sha256(
            json.dumps(manifest_payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        profile = self._profile(files)
        return RepositorySnapshot(
            source=source,
            root=str(root),
            files=tuple(files),
            skipped=tuple(skipped),
            profile=profile,
            manifest_sha256=manifest,
        )

    @staticmethod
    def _profile(files: list[FileEntry]) -> ProjectProfile:
        languages = Counter(item.language for item in files if item.language)
        paths = {item.path for item in files}
        names = {Path(item.path).name for item in files}
        config_files = sorted(
            path
            for path in paths
            if Path(path).name in CONFIG_NAMES or path.startswith(".github/workflows/")
        )
        test_roots = sorted(
            {
                path.split("/", 1)[0]
                for path in paths
                if path.startswith(("tests/", "test/", "spec/"))
            }
        )
        managers = sorted({label for name, label in PACKAGE_MANAGERS.items() if name in names})
        return ProjectProfile(
            languages=dict(sorted(languages.items())),
            config_files=tuple(config_files),
            test_roots=tuple(test_roots),
            package_managers=tuple(managers),
        )


class GitHubRepositoryIngestor:
    """Clone a public GitHub repository into an isolated temporary directory, then scan it."""

    def __init__(self, policy: SafetyPolicy, git_executable: str = "git") -> None:
        self.policy = policy
        self.git_executable = git_executable
        self.local = LocalRepositoryIngestor(policy)

    def supports(self, source: RepositorySource) -> bool:
        return source.kind is SourceKind.GITHUB

    def ingest(self, source: RepositorySource, options: InspectOptions) -> RepositorySnapshot:
        if not self.supports(source):
            raise ValueError(f"Unsupported source kind: {source.kind}")
        normalized = self.policy.validate_github_url(source.locator)
        with tempfile.TemporaryDirectory(prefix="repo-repair-agent-") as temp:
            destination = Path(temp) / "repository"
            argv = [
                self.git_executable,
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "credential.helper=",
                "clone",
                "--depth=1",
                "--single-branch",
                "--no-tags",
            ]
            if source.revision:
                argv.extend(["--branch", source.revision])
            argv.extend(["--", normalized, str(destination)])
            started = perf_counter()
            environment = os.environ.copy()
            environment.update(
                {
                    "GIT_ASKPASS": "/usr/bin/false",
                    "GIT_CONFIG_GLOBAL": "/dev/null",
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_TERMINAL_PROMPT": "0",
                }
            )
            try:
                completed = subprocess.run(
                    argv,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=self.policy.command_timeout_seconds,
                    env=environment,
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("GitHub clone timed out") from exc
            if completed.returncode != 0:
                detail = completed.stderr.strip()[-500:]
                raise RuntimeError(f"GitHub clone failed: {detail}")
            _ = perf_counter() - started
            snapshot = self.local.scan(
                destination,
                RepositorySource(
                    kind=SourceKind.GITHUB,
                    locator=source.locator,
                    revision=source.revision,
                ),
                options,
            )
            return snapshot.model_copy(update={"root": "<temporary-clone>"})
