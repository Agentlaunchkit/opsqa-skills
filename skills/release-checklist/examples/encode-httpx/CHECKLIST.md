# Release checklist: encode/httpx

**Verdict: GO WITH RISKS**

This is a recommendation from public GitHub signals. It is not a ship decision. A human decides.
Facts fetched Dec 1, 2026 UTC from the GitHub REST API. Counts go stale.

## Why
- 1 open issue(s) labeled bug.
- 1 unreleased commit(s) on the default branch since 0.29.0.
- Latest default-branch push CI succeeded (https://github.com/encode/httpx/actions/runs/45852848438).
- No open issues labeled security or vulnerability.

## Repo
- URL: https://github.com/encode/httpx
- Description: A next generation HTTP client for Python. 🦋
- Default branch: `master`
- Stars: 15899 (snapshot)
- License: BSD-3-Clause
- Last push: Nov 26, 2026

## Latest release
- 0.29.0 (Version 0.29.0)
- Published: Nov 26, 2026
- URL: https://github.com/encode/httpx/releases/tag/0.29.0

## Unreleased commits on the default branch
- Ahead by 1, behind by 0.
- Compare: https://github.com/encode/httpx/compare/0.29.0...master
- `e347fb5e93` Fix Python version in publish.yml (#3872) (Nov 26, 2026)

## Default-branch CI
Active workflows:
- Publish (`.github/workflows/publish.yml`)
- Test Suite (`.github/workflows/test-suite.yml`)
- Latest completed push run: Test Suite — **success** on Nov 26, 2026 (`e347fb5e93`)
- https://github.com/encode/httpx/actions/runs/45852848438

## Open issues and pull requests
- Open issues (excluding PRs): 63
- Open issues labeled `bug`: 1
  - #914 Windows - Python 3.8+ raises "RuntimeError: Event Loop is closed" on exit. (Apr 30, 2020) — https://github.com/encode/httpx/issues/914
- Open issues labeled `security` or `vulnerability`: 0
- Open pull requests: 107

## Rules used
- **NO-GO** if the latest default-branch push CI failed, or any open issue is labeled security or vulnerability.
- **GO WITH RISKS** if CI is missing or not green, bug-labeled issues are open, or there are unreleased commits / no latest release.
- **GO** only when those signals are visible and clean.
- Signals that cannot be read are risks, never a pass. The script does not tag or publish a release.

