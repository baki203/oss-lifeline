"""Inspect a Git repository for documented maintainer continuity."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from oss_lifeline.recovery import discover_recovery_map

CHECKS = [
    ("README.md", "Project purpose and basic setup", "HIGH"),
    ("LICENSE", "A clear license for reuse", "HIGH"),
    ("CONTRIBUTING.md", "How contributors can propose and verify changes", "MED"),
    ("CODE_OF_CONDUCT.md", "Community expectations and reporting route", "MED"),
    ("SECURITY.md", "A private vulnerability reporting path", "HIGH"),
    ("CODEOWNERS", "A backup reviewer for important changes", "MED"),
    ("CHANGELOG.md", "A user-facing record of releases", "LOW"),
]
CHECK_PATHS = {
    "README.md": ("README.md", "README.rst", "README.txt", "README"),
    "LICENSE": ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "COPYING.md"),
    "CONTRIBUTING.md": ("CONTRIBUTING.md", ".github/CONTRIBUTING.md", "docs/CONTRIBUTING.md"),
    "CODE_OF_CONDUCT.md": ("CODE_OF_CONDUCT.md", ".github/CODE_OF_CONDUCT.md", "docs/CODE_OF_CONDUCT.md"),
    "SECURITY.md": ("SECURITY.md", ".github/SECURITY.md", "docs/SECURITY.md"),
    "CODEOWNERS": ("CODEOWNERS", ".github/CODEOWNERS", "docs/CODEOWNERS"),
    "CHANGELOG.md": ("CHANGELOG.md", "CHANGES.md", "HISTORY.md", "docs/CHANGELOG.md"),
}


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True,
        timeout=10, check=False,
    )
    if result.returncode:
        return ""
    return result.stdout.strip()


def scan(path: str | Path) -> dict[str, Any]:
    root = Path(path).expanduser().resolve()
    if not root.is_dir() or not _git(root, "rev-parse", "--is-inside-work-tree") == "true":
        raise ValueError(f"Not a Git working tree: {root}")

    findings: list[dict[str, str]] = []
    check_paths = {
        name: next((candidate for candidate in CHECK_PATHS[name] if (root / candidate).is_file()), None)
        for name, _, _ in CHECKS
    }
    present = {name: check_paths[name] is not None for name, _, _ in CHECKS}
    score = 0
    for name, purpose, severity in CHECKS:
        if present[name]:
            score += 1
        else:
            findings.append({
                "severity": severity,
                "item": name,
                "finding": f"Missing {name}",
                "action": (
                    f"Add {name} at one of {', '.join(CHECK_PATHS[name])} "
                    f"to document {purpose.lower()}."
                ),
            })

    workflows = root / ".github" / "workflows"
    if not workflows.is_dir() or not any(p.is_file() for p in workflows.iterdir()):
        findings.append({"severity":"MED", "item":".github/workflows", "finding":"No GitHub Actions workflow found", "action":"Document a repeatable build and release check, or explain the project's CI elsewhere."})
    else:
        score += 1
    if not (root / ".github" / "dependabot.yml").is_file() and not (root / ".github" / "dependabot.yaml").is_file():
        findings.append({"severity":"LOW", "item":"dependency updates", "finding":"No Dependabot configuration found", "action":"Enable dependency update alerts or document another update process."})
    else:
        score += 1

    commit_date = _git(root, "log", "-1", "--format=%cI")
    age_days = None
    if commit_date:
        try:
            last = datetime.fromisoformat(commit_date.replace("Z", "+00:00"))
            age_days = max(0, (datetime.now(timezone.utc) - last).days)
            if age_days > 365:
                findings.append({"severity":"LOW", "item":"recent maintenance", "finding":f"Latest local commit is {age_days} days old", "action":"Confirm whether the project is still maintained; update status or schedule a maintenance review."})
        except ValueError:
            pass

    shallow = _git(root, "rev-parse", "--is-shallow-repository") == "true"
    authors = "" if shallow else _git(root, "shortlog", "-s", "-n", "--all")
    contributors = sum(1 for line in authors.splitlines() if line.strip())
    if shallow:
        findings.append({"severity":"LOW", "item":"Git history depth", "finding":"Local checkout is shallow; contributor count is incomplete", "action":"For a full contributor signal in GitHub Actions, set actions/checkout with fetch-depth: 0."})
    elif contributors == 1:
        findings.append({"severity":"MED", "item":"maintainer continuity", "finding":"Local history has one distinct author", "action":"Document recovery and release steps, and consider adding a trusted backup maintainer."})
    elif contributors == 0:
        findings.append({"severity":"LOW", "item":"maintainer continuity", "finding":"No local author history found", "action":"Review the repository's contributor and maintainer records."})

    remote = _git(root, "remote", "get-url", "origin")
    # Never include credentials embedded in an HTTPS remote URL.
    if "@" in remote and "://" in remote:
        remote = remote.split("@", 1)[1]
    recovery_map = discover_recovery_map(root)
    return {
        "project": root.name,
        "path": str(root),
        "remote": remote or None,
        "score": score,
        "score_max": 9,
        "checks": present,
        "check_paths": check_paths,
        "contributors_count": None if shallow else contributors,
        "history_shallow": shallow,
        "latest_commit_age_days": age_days,
        "findings": findings,
        "recovery_map": recovery_map,
        "privacy": "Local scan; no uploads or telemetry. Workflow files are read line by line only to list secret-reference names; workflow contents, secret values, contributor identities, and commit messages are not output.",
    }


def render_report(data: dict[str, Any]) -> str:
    lines = [f"# Continuity report: {data['project']}", "", f"Readiness checklist: **{data['score']}/{data['score_max']}**", "", "This is a documentation checklist, not a security or quality certification.", ""]
    if data["remote"]:
        lines += [f"Remote: `{data['remote']}`", ""]
    lines += ["## Recognized documents", ""]
    for name, path in data["check_paths"].items():
        lines.append(f"- `{name}`: `{path}`" if path else f"- `{name}`: not found")
    lines += ["", "## Findings", ""]
    if not data["findings"]:
        lines.append("No gaps were detected by this checklist. Review the handoff sheet anyway.")
    for item in sorted(data["findings"], key=lambda x: (x["severity"] != "HIGH", x["severity"] != "MED", x["item"])):
        lines.append(f"- **{item['severity']} · {item['item']}** — {item['finding']}. {item['action']}")
    contributor_text = "incomplete (shallow history)" if data["history_shallow"] else f"{data['contributors_count']} (identities omitted)"
    lines += ["", "## Local signals", "", f"- Distinct authors in local Git history: {contributor_text}", f"- Days since latest local commit: {data['latest_commit_age_days'] if data['latest_commit_age_days'] is not None else 'unknown'}", "", data["privacy"]]
    recovery = data["recovery_map"]
    lines += ["", "## Recovery map", ""]
    lines.append("- Build and package manifests: " + (", ".join(f"`{name}`" for name in recovery["manifests"]) or "none detected"))
    lines.append("- GitHub workflows: " + (", ".join(f"`{name}`" for name in recovery["workflows"]) or "none detected"))
    lines.append("- Likely release workflows: " + (", ".join(f"`{name}`" for name in recovery["release_workflows"]) or "none identified by filename; review the workflow list"))
    lines.append("- Repository secret names referenced by workflows: " + (", ".join(f"`{name}`" for name in recovery["secret_names"]) or "none detected"))
    return "\n".join(lines) + "\n"


def handoff_template(project: str, recovery: dict[str, Any]) -> str:
    manifests = ", ".join(f"`{name}`" for name in recovery["manifests"]) or "None detected"
    workflows = ", ".join(f"`{name}`" for name in recovery["workflows"]) or "None detected"
    release_workflows = ", ".join(f"`{name}`" for name in recovery["release_workflows"]) or "Not identified by filename; review the workflow list"
    secret_names = ", ".join(f"`{name}`" for name in recovery["secret_names"]) or "None detected"
    return f"""# Maintainer handoff: {project}

Fill this in while you still have access. **Never put passwords, API keys, recovery codes, or private user data in this file.** Store credentials in an approved password manager and grant access there.

## People and authority
- Primary maintainer:
- Backup maintainer:
- How ownership transfer is approved:
- Where contributor decisions are recorded:

## Build and release
- Detected manifests: {manifests}
- Detected GitHub workflows: {workflows}
- Likely release workflows: {release_workflows}
- Repository secret names referenced by workflows (values are never output): {secret_names}
- Supported platforms and runtimes:
- Clean build command:
- Required checks before merge:
- Release steps, in order:
- Package registries and release account owner:
- Rollback or yanking procedure:

## Operations
- CI, hosting, domains, and billing owners:
- Renewal dates and where to find them securely:
- Backups and restore steps:
- External services and what breaks if they stop:

## Security and incidents
- Private vulnerability reporting location:
- Who triages reports:
- How to publish an advisory and release a fix:
- Incident escalation contacts:

## Project state
- Known high-risk areas:
- Open decisions or blockers:
- Next 3 maintenance tasks:
- Date this handoff was reviewed:
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oss-lifeline", description="Local-first continuity checklist for Git repositories")
    parser.add_argument("repository", nargs="?", default=".", help="path to a local Git working tree")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    parser.add_argument("--github-summary", action="store_true", help="append a Markdown report to GITHUB_STEP_SUMMARY")
    parser.add_argument("--fail-on-high", action="store_true", help="exit with status 1 when HIGH findings exist")
    parser.add_argument("--output", type=Path, help="write report and handoff sheet to a new directory")
    args = parser.parse_args(argv)
    try:
        data = scan(args.repository)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"oss-lifeline: {exc}", file=sys.stderr)
        return 2
    if args.output and args.github_summary:
        parser.error("--output and --github-summary cannot be combined")
    if args.output:
        out = args.output.expanduser().resolve()
        try:
            out.mkdir(parents=True, exist_ok=False)
            (out / "CONTINUITY.md").write_text(render_report(data), encoding="utf-8")
            (out / "HANDOFF.md").write_text(handoff_template(data["project"], data["recovery_map"]), encoding="utf-8")
        except FileExistsError:
            print(f"oss-lifeline: output directory already exists: {out}", file=sys.stderr)
            return 2
        print(f"Wrote local continuity files to {out}")
    elif args.github_summary:
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if not summary_path:
            print("oss-lifeline: GITHUB_STEP_SUMMARY is not set", file=sys.stderr)
            return 2
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(render_report(data) + "\n")
        print(f"Appended continuity report to {summary_path}")
    elif args.json:
        print(json.dumps(data, indent=2))
    else:
        print(f"OSS Lifeline — {data['project']}\nContinuity readiness: {data['score']}/{data['score_max']}\n")
        for item in data["findings"]:
            print(f"{item['severity']}  {item['finding']} — {item['action']}")
        print("\nGenerated locally. No repository data was uploaded.")
    if args.fail_on_high and any(item["severity"] == "HIGH" for item in data["findings"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
