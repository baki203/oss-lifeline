"""Discover repository breadcrumbs that help a successor resume maintenance."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

SECRET_REFERENCE = re.compile(
    r"\$\{\{\s*secrets(?:\.([A-Za-z_][A-Za-z0-9_]*)|\[\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]\s*\])\s*\}\}"
)
MANIFESTS = (
    "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "package.json",
    "Cargo.toml", "go.mod", "Gemfile", "composer.json", "pom.xml",
    "build.gradle", "build.gradle.kts", "Makefile", "Dockerfile",
)
RELEASE_HINTS = ("release", "publish", "deploy", "package")


def discover_recovery_map(root: Path) -> dict[str, Any]:
    """Return repository paths and secret-reference names, never workflow contents."""
    manifests = [name for name in MANIFESTS if (root / name).is_file()]
    workflow_root = root / ".github" / "workflows"
    workflows: list[str] = []
    release_workflows: list[str] = []
    secret_names: set[str] = set()

    if workflow_root.is_dir():
        for path in sorted(workflow_root.iterdir()):
            if not path.is_file() or path.suffix.lower() not in {".yml", ".yaml"}:
                continue
            relative = path.relative_to(root).as_posix()
            workflows.append(relative)
            if any(hint in path.stem.lower() for hint in RELEASE_HINTS):
                release_workflows.append(relative)
            try:
                if path.stat().st_size <= 1_000_000:
                    with path.open(encoding="utf-8", errors="replace") as workflow:
                        for line in workflow:
                            for match in SECRET_REFERENCE.finditer(line):
                                secret_names.update(name for name in match.groups() if name)
            except OSError:
                continue

    secret_names = {name for name in secret_names if name.casefold() != "github_token"}
    return {
        "manifests": manifests,
        "workflows": workflows,
        "release_workflows": release_workflows,
        "secret_names": sorted(secret_names, key=str.casefold),
    }
