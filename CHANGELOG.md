# Changelog

## Unreleased

- Recognize core maintainer documents in common `.github/` and `docs/` locations and show the detected paths in reports.

## 0.3.0 — 2026-12-19

- Add a recovery map to reports and handoff files: build manifests, workflow paths, likely release workflows, and secret-reference names.
- Read workflow files line by line and never output their contents or secret values.

## 0.2.2 — 2026-12-19

- Add GitHub Marketplace branding and package workflow status badge.

## 0.2.1 — 2026-12-19

- Detect shallow Git history and avoid reporting an incomplete author count as authoritative.
- Document `fetch-depth: 0` for the GitHub Action example.

## 0.2.0 — 2026-12-19

- Add a composite GitHub Action that writes the continuity report to the job summary.
- Add optional failure on high-priority findings.

## 0.1.0 — 2026-12-19

- Initial local-first maintainer continuity scan.
- Generate a continuity report and handoff template without uploading repository data.
