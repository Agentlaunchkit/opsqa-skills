# Test triage: encode/httpx

Run: [Test Suite #46307152808](https://github.com/encode/httpx/actions/runs/46307152808) — **failure**
Event: `pull_request` on `fix-invalid-port-range` (`c7086b80fd`)
Started: Nov 29, 2026 UTC. Facts fetched Dec 1, 2026 UTC.
Display title (from GitHub): Raise InvalidURL for out-of-range ports

This report lists named test failures from failed job logs. It does not rerun CI or file issues. A human decides what to change.

## Counts (from pytest summary in the failed job log)
- Failed: 1. Passed: 1419. Skipped: 1. Errors: 0.

## Failed tests
| Test | Job | Error |
|---|---|---|
| `tests/test_exceptions.py::test_httpcore_exception_mapping (line 45)` | Python 3.14 | httpx.InvalidURL: Invalid port: '123456' |

## Jobs
- Failed jobs: 1. Cancelled jobs: 4.
- **Python 3.10** — cancelled; steps: Run tests (cancelled) — https://github.com/encode/httpx/actions/runs/46307152808/job/141485006558
- **Python 3.11** — cancelled; steps: Run tests (cancelled) — https://github.com/encode/httpx/actions/runs/46307152808/job/141485006752
- **Python 3.12** — cancelled; steps: Run tests (cancelled) — https://github.com/encode/httpx/actions/runs/46307152808/job/141485006814
- **Python 3.13** — cancelled; steps: Build package & docs (cancelled) — https://github.com/encode/httpx/actions/runs/46307152808/job/141485006828
- **Python 3.14** — failure; steps: Run tests (failure) — https://github.com/encode/httpx/actions/runs/46307152808/job/141485006853

## First action (from the evidence only)
- Start with `tests/test_exceptions.py::test_httpcore_exception_mapping` in `tests/test_exceptions.py`.
- Error from the log: `httpx.InvalidURL: Invalid port: '123456'`.
- GitHub's display title for the run is 'Raise InvalidURL for out-of-range ports'. Treat any link to a PR change as a hypothesis until you read the diff.

## Rules
- Do not call a failure a flake unless this report shows mixed results for the same test. A single failed run is not enough.
- Cancelled jobs after a sibling failure are recorded as cancelled, not as extra test failures.
- Counts and names come from the logs. If logs are not visible, say so.

