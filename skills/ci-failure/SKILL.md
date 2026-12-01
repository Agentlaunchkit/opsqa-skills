---
name: ci-failure
description: Classify the first failed job and step of a public GitHub Actions run (test, lint, build, dependency, permissions, timeout, checkout, cancelled-cascade, or unknown) and quote the causal error from the job log. Use when the user says CI is red, a workflow failed, or they paste an Actions run URL and want the root-cause class — not a list of test names (use test-triage for that). Never reruns jobs or pushes a fix unless asked.
license: MIT
---

# ci-failure

Name the first failed job and step, quote the first causal error, and classify it. This skill explains the *pipeline step*. For a list of named test failures, use `test-triage` on the same run.

## When to use
- "Why is CI red on owner/repo?" / "Triage this Actions run" / a pasted `https://github.com/<owner>/<repo>/actions/runs/<id>` URL
- The failure might be install, lint, build, permissions, or a cancelled cascade, not just tests

## Steps
1. **Collect and render**:
   ```bash
   python3 scripts/ci_failure.py owner/repo -o out/
   python3 scripts/ci_failure.py owner/repo --run 46307152808 -o out/
   python3 scripts/ci_failure.py owner/repo --run https://github.com/encode/httpx/actions/runs/46307152808 -o out/
   ```
   Writes `out/REPORT.md`, `out/facts.json`, and `out/excerpt.txt`. Set `GITHUB_TOKEN` if logs or the API are rate-limited (optional). Parser self-check: `python3 scripts/ci_failure.py --self-test`.
2. **If `--run` is omitted**, the script uses the latest completed Actions run whose conclusion is `failure`.
3. **Read the report before handing it over:**
   - The classification matches the evidence sentence (step name and/or quoted log).
   - If the class is `unknown` or logs are "not visible," leave it. Do not upgrade it to a flake or a product bug.
   - Cancelled jobs are listed as cascade, not as the cause, when a sibling job actually failed.
4. **Deliver** `REPORT.md` and the fetch date. Suggest `test-triage` when the class is `test`.

## Classification (single run only)
`test` · `lint` · `build` · `dependency` · `permissions` · `timeout` · `checkout` · `cancelled-cascade` · `unknown`

Do not emit `flake` from one run. That needs mixed results for the same job on the same commit.

## Rules
- Facts only from the run, job metadata, annotations, and the failed job's log excerpt.
- Do not rerun workflows, push a fix, or comment unless the user explicitly asks for that exact action.
- Do not paste secret values if they appear in logs; redacted or stop.

## Examples
See `examples/encode-httpx/` for a real report on [encode/httpx Actions run 46307152808](https://github.com/encode/httpx/actions/runs/46307152808) (fetched Dec 1, 2026).
