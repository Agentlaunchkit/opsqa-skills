# Release checklist: pallets/click

**Verdict: GO WITH RISKS**

This is a recommendation from public GitHub signals. It is not a ship decision. A human decides.
Facts fetched Dec 1, 2026 UTC from the GitHub REST API. Counts go stale.

## Why
- 28 unreleased commit(s) on the default branch since 8.5.1.
- Latest default-branch push CI succeeded (https://github.com/pallets/click/actions/runs/43914309534).
- No open issues labeled security or vulnerability.
- No open issues labeled bug.

## Repo
- URL: https://github.com/pallets/click
- Description: Python composable command line interface toolkit
- Default branch: `main`
- Stars: 17853 (snapshot)
- License: BSD-3-Clause
- Last push: Nov 16, 2026

## Latest release
- 8.5.1
- Published: Nov 6, 2026
- URL: https://github.com/pallets/click/releases/tag/8.5.1

## Unreleased commits on the default branch
- Ahead by 28, behind by 0.
- Compare: https://github.com/pallets/click/compare/8.5.1...main
- `831a687bc8` Merge branch 'main' into stable (Nov 6, 2026)
- `dd149eb312` Merge stable into main (#3910) (Nov 6, 2026)
- `e57387dc36` Add Python 3.15 to the test matrix (#3909) (Nov 6, 2026)
- `fdb65f4809` Add `context_settings` parameter to `CliRunner.invoke` (#3896) (Nov 6, 2026)
- `2e2fcd59e6` Document Click UI scope and direction (#3898) (Nov 6, 2026)
- `8abb77a843` Merge stable into main (#3911) (Nov 6, 2026)
- `7996a89c5a` Help pages no longer break a line within a hyphenated word (Nov 2, 2026)
- `cad975587f` The parameter receives an open file object, not a path (Nov 12, 2026)
- `a2b9b2f295` Drop support for Python 3.10 (Nov 12, 2026)
- `a46a95c733` Help pages no longer break a line within a hyphenated word (#3902) (Nov 12, 2026)
- `8d0cd41bb5` The parameter receives an open file object, not a path (#3918) (Nov 12, 2026)
- `e38188e9e2` Drop support for Python 3.10 (#3920) (Nov 12, 2026)
- `8847720881` Use `t.Self` and `catch_warnings()` filter arguments (Nov 14, 2026)
- `34e513b402` Drop `Sentinel.__copy__` and `__deepcopy__`, test its `object()` values (Nov 14, 2026)
- `08b803cf32` Python 3.11 cleanups (#3921) (Nov 16, 2026)

## Default-branch CI
Active workflows:
- Lock inactive closed issues (`.github/workflows/lock.yaml`)
- Nightly tests (`.github/workflows/nightly.yaml`)
- pre-commit (`.github/workflows/pre-commit.yaml`)
- Publish (`.github/workflows/publish.yaml`)
- QualityRisk Bootstrap (Tests + Sonar) (`.github/workflows/qualityrisk_bootstrap.yaml`)
- Tests (`.github/workflows/tests.yaml`)
- GitHub Actions security analysis with zizmor (`.github/workflows/zizmor.yaml`)
- Latest completed push run: Tests — **success** on Nov 16, 2026 (`08b803cf32`)
- https://github.com/pallets/click/actions/runs/43914309534

## Open issues and pull requests
- Open issues (excluding PRs): 74
- Open issues labeled `bug`: 0
- Open issues labeled `security` or `vulnerability`: 0
- Open pull requests: 8

## Rules used
- **NO-GO** if the latest default-branch push CI failed, or any open issue is labeled security or vulnerability.
- **GO WITH RISKS** if CI is missing or not green, bug-labeled issues are open, or there are unreleased commits / no latest release.
- **GO** only when those signals are visible and clean.
- Signals that cannot be read are risks, never a pass. The script does not tag or publish a release.

