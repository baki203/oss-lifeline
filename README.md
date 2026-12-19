# OSS Lifeline

[![Package](https://github.com/baki203/oss-lifeline/actions/workflows/package.yml/badge.svg)](https://github.com/baki203/oss-lifeline/actions/workflows/package.yml)

**Could another maintainer keep your project alive if you disappeared tomorrow?**

OSS Lifeline is a local-first maintainer handoff map. Alongside continuity gaps, it points a successor to build manifests, GitHub workflows, likely release workflows, and repository secret names referenced by those workflows, then adds those clues to a fill-in handoff sheet.

## Why this exists

Maintainer succession is a practical failure point across open source. Projects can have working code but no documented release path, security contact, backup owner, or recovery steps. OSS Lifeline turns those gaps into a short, concrete checklist before a maintainer needs to step away.

## Install

Requires Python 3.10+ and Git.

```console
python -m pip install .
oss-lifeline .
```

## Run

```console
oss-lifeline /path/to/repository
oss-lifeline . --output ./maintainer-handoff
oss-lifeline . --json
```

The scan does not contact GitHub, upload files, or send telemetry. It checks filenames and local Git metadata, and reads workflow files line by line only to identify references such as `${{ secrets.PYPI_TOKEN }}`. It never outputs workflow contents or secret values, and omits contributor names, emails, and commit messages. Review generated files before sharing; repository paths, workflow filenames, secret-reference names, and dates can still reveal information.

The default output is printed to the terminal. `--output` writes `CONTINUITY.md` and `HANDOFF.md` into a new directory and refuses to overwrite an existing one.

## GitHub Action

Add the continuity report to a pull request's workflow summary:

```yaml
name: Maintainer continuity
on: [pull_request, workflow_dispatch]
permissions:
  contents: read
jobs:
  continuity:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0 # lets the contributor signal use complete Git history
      - uses: baki203/oss-lifeline@v0.3.0
        with:
          fail-on-high: 'false'
```

Set `fail-on-high: 'true'` if missing high-priority documentation should fail the step. The action only reads the checked-out files and local Git history, and writes the report to the job summary.
Use `fetch-depth: 0` with `actions/checkout` for the contributor count. Shallow checkouts are detected and reported as incomplete rather than treated as one-author projects.

## What it checks

- Project basics: README, license, contribution and conduct guidance
- Security reporting and ownership (`SECURITY.md`, `CODEOWNERS`)
- Release and automation signals (changelog, workflows, dependency update config)
- A recovery map of build manifests, workflow paths, likely release workflows, and secret-reference names
- Local Git history recency and number of distinct contributors, without printing identities

For core documents, OSS Lifeline recognizes common locations such as `.github/` and `docs/` for contribution, security, conduct, and ownership files. The Markdown report shows the exact path it found; JSON includes the same locations in `check_paths`.

It prioritizes missing operational documentation and proposes next steps. A score is a checklist aid, not a quality, security, or project-health certification. A repository with one maintainer is not automatically unhealthy; it is a signal to document recovery and invite a backup.

## Example

```text
OSS Lifeline — ./my-library
Continuity readiness: 4/10

HIGH  No SECURITY.md — document a private vulnerability reporting route.
HIGH  No release workflow found — write down the exact release and publish steps.
MED   No CODEOWNERS — name a backup reviewer for critical paths.
...

Generated locally. No repository data was uploaded.
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Please do not include private repository contents, secrets, or contributor personal data in issues.

## License

MIT. See [LICENSE](LICENSE).
