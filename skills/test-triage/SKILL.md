---
name: test-triage
description: Group named test failures from a public GitHub Actions run (latest failed run, or a run id/URL) by downloading failed-job logs and parsing pytest, go test, jest, or unittest output. Use when the user asks why tests failed, to triage a red CI test job, or to list which tests broke on a PR. Facts only; never reruns jobs or files issues unless asked.
license: MIT
---

# test-triage

Turn one failed Actions run into a list of named test failures, with log evidence. This skill lists tests. For the failing *step* (install, lint, build, permissions), use `ci-failure`.

## When to use
- "Triage the failing tests on owner/repo" / "Which tests failed on this run / PR?"
- A CI test job is red and the user wants names, counts, and a first action

## Steps
1. **Collect and render**:
   ```bash
   python3 scripts/test_triage.py owner/repo -o out/
   python3 scripts/test_triage.py owner/repo --run 46307152808 -o out/
   python3 scripts/test_triage.py owner/repo --run https://github.com/encode/httpx/actions/runs/46307152808 -o out/
   ```
   Writes `out/TRIAGE.md`, `out/facts.json`, and `out/excerpt.txt` (the failure section only — not the full log). Set `GITHUB_TOKEN` if logs or the API are rate-limited (optional). Parser self-check: `python3 scripts/test_triage.py --self-test`.
2. **If `--run` is omitted**, the script uses the latest completed Actions run whose conclusion is `failure`.
3. **Read the triage before handing it over:**
   - Test names and counts appear in the log excerpt.
   - Cancelled sibling jobs are not counted as extra test failures.
   - Do not call anything a flake from a single run.
4. **Deliver** `TRIAGE.md` and the fetch date. Pair with `ci-failure` on the same run when the failure might not be a test.

## Rules
- Facts only from the run, its jobs, and failed-job logs. If logs are not visible, say so and stop guessing names.
- Do not rerun workflows, comment on the PR, or open issues unless the user explicitly asks for that exact action.
- A hypothesis that a PR caused the failure must be labeled as a hypothesis and tied to a visible title or diff, not stated as fact.

## Examples
See `examples/encode-httpx/` for a real triage of [encode/httpx Actions run 46307152808](https://github.com/encode/httpx/actions/runs/46307152808) (PR #3883, fetched Dec 1, 2026).
