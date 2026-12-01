# opsqa-skills

**Release checks, test triage, and CI failure reports from public GitHub facts.**

Agent skills that read a repo's releases, issues, and Actions runs, then write a go/no-go checklist, a list of named test failures, or a classified failing step. Numbers come from the API and job logs. Missing data is "not visible," never a pass. Nothing is tagged, rerun, commented, or pushed unless a human says so.

Three free skills. They run locally and do not change a repo unless you ask.

## Skills

| Skill | What it makes | Example |
|---|---|---|
| [`release-checklist`](skills/release-checklist/SKILL.md) | A pre-release **GO / GO WITH RISKS / NO-GO** checklist (`CHECKLIST.md`) from latest release, unreleased commits, default-branch CI, and open bug/security issues | [encode/httpx](skills/release-checklist/examples/encode-httpx/CHECKLIST.md) · [pallets/click](skills/release-checklist/examples/pallets-click/CHECKLIST.md) |
| [`test-triage`](skills/test-triage/SKILL.md) | Named test failures from a failed Actions run (`TRIAGE.md`), grouped from pytest / go test / jest / unittest logs | [encode/httpx run 46307152808](skills/test-triage/examples/encode-httpx/TRIAGE.md) |
| [`ci-failure`](skills/ci-failure/SKILL.md) | The first failed job and step, a quoted error, and a class (`test`, `lint`, `build`, `dependency`, `permissions`, `timeout`, `checkout`, `cancelled-cascade`, or `unknown`) | [encode/httpx run 46307152808](skills/ci-failure/examples/encode-httpx/REPORT.md) |

`ci-failure` is the third skill because skills.sh already has many CI-failure triage skills (demand is real). This one is a working script plus a fact-stamped example, and it will not call a single red run a flake.

Examples were generated on Dec 1, 2026 from public repos. Issue counts, stars, and CI status go stale. [`encode/httpx`](https://github.com/encode/httpx) is a **GO WITH RISKS** checklist (1 open bug, 1 unreleased commit, default-branch CI green); its triage and CI reports use [Actions run 46307152808](https://github.com/encode/httpx/actions/runs/46307152808), a failed Test Suite on a PR branch. [`pallets/click`](https://github.com/pallets/click) is a second **GO WITH RISKS** checklist with a different risk (28 unreleased commits, no open bugs, default-branch CI green).

## One-line demos

```bash
python3 skills/release-checklist/scripts/release_checklist.py encode/httpx -o out/
# Verdict: GO WITH RISKS — 1 open bug, 1 unreleased commit, default-branch CI green (as of Dec 1, 2026).

python3 skills/release-checklist/scripts/release_checklist.py pallets/click -o out/
# Verdict: GO WITH RISKS — 28 unreleased commits, no open bugs, default-branch CI green (as of Dec 1, 2026).

python3 skills/test-triage/scripts/test_triage.py encode/httpx --run 46307152808 -o out/
# 1 failed / 1419 passed: tests/test_exceptions.py::test_httpcore_exception_mapping expected ConnectError, got InvalidURL.

python3 skills/ci-failure/scripts/ci_failure.py encode/httpx --run 46307152808 -o out/
# Class: test. First failed step: Python 3.14 / Run tests. Four sibling jobs cancelled.
```

Parser self-checks (no network):

```bash
python3 skills/test-triage/scripts/test_triage.py --self-test
python3 skills/ci-failure/scripts/ci_failure.py --self-test
```

## Install

Each skill is a folder with a `SKILL.md` ([Agent Skills format](https://agentskills.io)).

**skills.sh (Claude Code, Codex, Cursor and others):**
```bash
npx skills add Agentlaunchkit/opsqa-skills
```

**Claude Code plugin marketplace:**
```
/plugin marketplace add Agentlaunchkit/opsqa-skills
/plugin install opsqa@opsqa-skills
```

**Manual:** copy `skills/<name>/` into your agent's skills folder.

Then ask: *"Is encode/httpx ready to release?"* or *"Triage Actions run 46307152808."*

## Requirements

- Python 3.8+ (standard library only)
- Network access to `api.github.com`. Set `GITHUB_TOKEN` to raise the rate limit and to download job logs (optional, but some log redirects need it).

## Principles

- **Facts, not vibes.** Numbers come from the API or the job log, with the date they were read. Calendar dates (`Dec 1, 2026`), not "today."
- **Missing is missing.** If a signal or a log is not visible, the report says so. It is never treated as a pass.
- **Drafts only.** The skills do not tag a release, rerun a workflow, comment, or push a fix unless you ask for that exact action.
- **No flake from one run.** A single failed run is not evidence of intermittency.

## License

MIT. Example outputs describe third-party projects (`encode/httpx` and `pallets/click`, both BSD-3-Clause) and contain no code copied from them beyond short log excerpts needed to show a real failure; names and trademarks belong to their owners.
