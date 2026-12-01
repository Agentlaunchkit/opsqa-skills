#!/usr/bin/env python3
"""Triage failing tests from a public GitHub Actions run.

Usage: test_triage.py owner/repo [--run ID|URL] [-o out/]
       test_triage.py --self-test

Finds the latest failed run (or a given run), downloads failed-job logs,
and groups named test failures. Set GITHUB_TOKEN to raise the rate limit
and to fetch logs on some repos (optional). Missing data is "not visible".
The script does not rerun jobs, comment, or open issues.
"""
from __future__ import annotations

import argparse
import datetime
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile

API = "https://api.github.com"
UA = "opsqa-skills"

# ---- GitHub helpers ----

def utc_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def human_date(iso):
    if not iso:
        return None
    dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(datetime.timezone.utc)
    return dt.strftime("%b %d, %Y").replace(" 0", " ")


def token():
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def _request(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": UA})
    tok = token()
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    return req


def get(path, params=None, optional=False):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(_request(url), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if optional or e.code in (404, 422):
            return None
        if e.code == 403:
            sys.exit("GitHub API rate limit or forbidden. Set GITHUB_TOKEN and retry.")
        raise


class _StripAuthRedirect(urllib.request.HTTPRedirectHandler):
    """Do not forward the GitHub token to signed log-storage URLs."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return urllib.request.Request(
            newurl,
            headers={"User-Agent": UA, "Accept": "application/octet-stream"},
        )


def get_bytes(path, optional=False):
    url = API + path
    opener = urllib.request.build_opener(_StripAuthRedirect)
    try:
        with opener.open(_request(url), timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if optional or e.code in (404, 403, 410):
            return None
        raise



def pulls_for_sha(repo, sha):
    if not sha:
        return []
    data = get(f"/repos/{repo}/commits/{sha}/pulls", optional=True)
    out = []
    if not isinstance(data, list):
        return out
    for p in data:
        out.append({"number": p.get("number"), "url": p.get("html_url"), "title": p.get("title")})
    return out

def parse_run_ref(value):
    if value is None:
        return None
    m = re.search(r"/actions/runs/(\d+)", value)
    if m:
        return int(m.group(1))
    if value.isdigit():
        return int(value)
    sys.exit(f"not a run id or Actions URL: {value}")


# ---- log parsing ----

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z (.*)$")
PYTEST_COUNT = re.compile(
    r"=+ (?:(\d+) failed)?(?:, )?(?:(\d+) passed)?(?:, )?(?:(\d+) skipped)?(?:, )?(?:(\d+) (?:error|errors))?.* in "
)
PYTEST_FAILED_LINE = re.compile(r"^FAILED (\S+?)(?: - |$)")
PYTEST_HEADER = re.compile(r"^_{3,}\s*(.+?)\s*_{3,}$")
FILELINE = re.compile(r"^(\S+\.(?:py|js|ts|tsx|rb|go)):(\d+)")
GO_FAIL = re.compile(r"^--- FAIL: (\S+)")
JEST_FAIL = re.compile(r"^●\s+(.+)$")
UNITTEST_FAIL = re.compile(r"^FAIL: (\S+)")


def strip_log_line(line):
    line = ANSI.sub("", line.replace("\ufeff", "")).rstrip("\n")
    m = TS.match(line)
    return m.group(1) if m else line


def pytest_counts(text):
    for line in reversed(text.splitlines()):
        m = PYTEST_COUNT.search(line.replace("=", " ").strip() and line)
        if not m:
            # try raw line with equals
            m = re.search(
                r"(\d+) failed(?:, (\d+) passed)?(?:, (\d+) skipped)?(?:, (\d+) (?:error|errors))?",
                line,
            )
            if not m:
                continue
            return {
                "failed": int(m.group(1)),
                "passed": int(m.group(2) or 0),
                "skipped": int(m.group(3) or 0),
                "errors": int(m.group(4) or 0),
            }
        return {
            "failed": int(m.group(1) or 0),
            "passed": int(m.group(2) or 0),
            "skipped": int(m.group(3) or 0),
            "errors": int(m.group(4) or 0),
        }
    return None


def parse_pytest_failures(text):
    lines = text.splitlines()
    start = None
    end = len(lines)
    for i, line in enumerate(lines):
        if re.match(r"=+\s*FAILURES\s*=+", line):
            start = i + 1
        elif start is not None and (
            re.match(r"=+\s*short test summary", line, re.I)
            or re.match(r"=+\s*\d+ failed", line)
        ):
            end = i
            break
    failures = []
    if start is None:
        return failures
    chunks = []
    cur = None
    buf = []
    for line in lines[start:end]:
        hm = PYTEST_HEADER.match(line.strip())
        if hm:
            if cur is not None:
                chunks.append((cur, buf))
            cur = hm.group(1).strip()
            buf = []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        chunks.append((cur, buf))
    for name, body in chunks:
        file_ = None
        lineno = None
        err = None
        e_lines = []
        for line in body:
            s = line.strip()
            fm = FILELINE.match(s)
            if fm and file_ is None and not s.startswith("http"):
                file_, lineno = fm.group(1), int(fm.group(2))
            if s.startswith("E ") or s.startswith("E\t"):
                e_lines.append(s[2:].strip())
        if e_lines:
            err = e_lines[-1] if len(e_lines) == 1 else e_lines[0]
            # prefer the actual exception line (last E)
            err = e_lines[-1]
        failures.append({
            "name": name,
            "nodeid": f"{file_}::{name}" if file_ else name,
            "file": file_,
            "line": lineno,
            "error": err,
            "framework": "pytest",
        })
    return failures


def parse_named_failures(text):
    """Collect named test failures from pytest/go/jest/unittest output."""
    found = []
    seen = set()

    def add(item):
        key = item.get("nodeid") or item.get("name")
        if key and key not in seen:
            seen.add(key)
            found.append(item)

    for item in parse_pytest_failures(text):
        add(item)
    for line in text.splitlines():
        s = line.strip()
        m = PYTEST_FAILED_LINE.match(s)
        if m:
            node = m.group(1)
            name = node.split("::")[-1]
            file_ = node.split("::")[0] if "::" in node else None
            add({"name": name, "nodeid": node, "file": file_, "line": None, "error": None, "framework": "pytest"})
            continue
        m = GO_FAIL.match(s)
        if m:
            add({"name": m.group(1), "nodeid": m.group(1), "file": None, "line": None, "error": None, "framework": "go"})
            continue
        m = UNITTEST_FAIL.match(s)
        if m:
            add({"name": m.group(1), "nodeid": m.group(1), "file": None, "line": None, "error": None, "framework": "unittest"})
            continue
        m = JEST_FAIL.match(s)
        if m:
            add({"name": m.group(1), "nodeid": m.group(1), "file": None, "line": None, "error": None, "framework": "jest"})
    return found


def decode_job_logs(blob):
    if not blob:
        return None
    if blob.startswith(b"PK"):
        texts = []
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for name in z.namelist():
                raw = z.read(name)
                texts.append(raw.decode("utf-8", "replace"))
        return "\n".join(texts)
    return blob.decode("utf-8", "replace")


def clean_log(text):
    return "\n".join(strip_log_line(l) for l in text.splitlines())


# ---- run selection ----

def latest_failed_run(repo):
    data = get(f"/repos/{repo}/actions/runs", {"status": "failure", "per_page": 15})
    if not data or not data.get("workflow_runs"):
        return None
    for run in data["workflow_runs"]:
        if run.get("status") == "completed" and run.get("conclusion") == "failure":
            return run
    return None


def job_payload(job):
    failed_steps = []
    for st in job.get("steps") or []:
        if st.get("conclusion") in ("failure", "cancelled", "timed_out"):
            failed_steps.append({
                "name": st.get("name"),
                "conclusion": st.get("conclusion"),
                "number": st.get("number"),
            })
    return {
        "id": job["id"],
        "name": job.get("name"),
        "conclusion": job.get("conclusion"),
        "html_url": job.get("html_url"),
        "started_at": job.get("started_at"),
        "completed_at": job.get("completed_at"),
        "failed_or_cancelled_steps": failed_steps,
    }


def collect(repo, run_id=None):
    info = get(f"/repos/{repo}")
    if not info:
        sys.exit(f"repo not found: {repo}")
    repo = info["full_name"]
    run = None
    chosen_how = "latest failed completed run"
    if run_id:
        run = get(f"/repos/{repo}/actions/runs/{run_id}")
        if not run:
            sys.exit(f"run not found: {run_id}")
        chosen_how = "requested run id"
    else:
        run = latest_failed_run(repo)
        if not run:
            sys.exit(f"no failed Actions runs were visible for {repo}")
    jobs_data = get(f"/repos/{repo}/actions/runs/{run['id']}/jobs", {"per_page": 100}, optional=True)
    jobs = [job_payload(j) for j in (jobs_data or {}).get("jobs") or []]
    failed_jobs = [j for j in jobs if j["conclusion"] == "failure"]
    cancelled_jobs = [j for j in jobs if j["conclusion"] == "cancelled"]

    tests = []
    counts = None
    log_status = []
    excerpts = []
    for job in failed_jobs:
        blob = get_bytes(f"/repos/{repo}/actions/jobs/{job['id']}/logs", optional=True)
        if not blob:
            log_status.append({"job": job["name"], "logs": "not visible"})
            continue
        text = clean_log(decode_job_logs(blob) or "")
        log_status.append({"job": job["name"], "logs": "ok"})
        c = pytest_counts(text)
        if c:
            counts = c  # last failed job with pytest summary; usually one
        named = parse_named_failures(text)
        for t in named:
            t["job"] = job["name"]
            t["job_url"] = job["html_url"]
            tests.append(t)
        # keep a short excerpt around FAILURES / first error
        excerpt = extract_excerpt(text)
        if excerpt:
            excerpts.append({"job": job["name"], "excerpt": excerpt})

    # PR number if this was a pull_request event
    prs = []
    for p in run.get("pull_requests") or []:
        prs.append({"number": p.get("number"), "url": p.get("html_url"), "title": p.get("title")})
    if not prs:
        prs = pulls_for_sha(repo, run.get("head_sha"))
    # display_title is useful context, not a root-cause claim by itself
    facts = {
        "repo": repo,
        "url": info["html_url"],
        "run": {
            "id": run["id"],
            "name": run.get("name"),
            "conclusion": run.get("conclusion"),
            "event": run.get("event"),
            "head_branch": run.get("head_branch"),
            "head_sha": run.get("head_sha"),
            "html_url": run.get("html_url"),
            "display_title": run.get("display_title"),
            "path": run.get("path"),
            "created_at": run.get("created_at"),
            "created_date": human_date(run.get("created_at")),
            "chosen_how": chosen_how,
        },
        "pull_requests": prs,
        "jobs": jobs,
        "failed_job_count": len(failed_jobs),
        "cancelled_job_count": len(cancelled_jobs),
        "log_status": log_status,
        "pytest_counts": counts,
        "failed_tests": tests,
        "excerpts": excerpts,
        "fetched_on": human_date(utc_iso()),
        "fetched_on_iso": utc_iso(),
        "source": "GitHub REST API + job logs",
    }
    return facts


def extract_excerpt(text, limit=80):
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.search(r"FAILURES|short test summary|--- FAIL: |FAIL: |● ", line):
            start = i
            break
    if start is None:
        errs = [i for i, l in enumerate(lines) if l.startswith("##[error]")]
        if not errs:
            return None
        start = max(0, errs[0] - 15)
    chunk = lines[start:start + limit]
    # trim trailing post-job cleanup
    out = []
    for l in chunk:
        if l.startswith("Post job cleanup"):
            break
        out.append(l)
    return "\n".join(out).strip()


def render(facts):
    lines = []
    a = lines.append
    run = facts["run"]
    a(f"# Test triage: {facts['repo']}")
    a("")
    a(f"Run: [{run['name']} #{run['id']}]({run['html_url']}) — **{run['conclusion']}**")
    a(f"Event: `{run.get('event')}` on `{run.get('head_branch')}` (`{(run.get('head_sha') or '')[:10]}`)")
    a(f"Started: {run.get('created_date')} UTC. Facts fetched {facts['fetched_on']} UTC.")
    if run.get("display_title"):
        a(f"Display title (from GitHub): {run['display_title']}")
    if facts.get("pull_requests"):
        prs = ", ".join(f"#{p['number']}" + (f" ({p['url']})" if p.get('url') else "") for p in facts["pull_requests"])
        a(f"Linked PRs: {prs}")
    a("")
    a("This report lists named test failures from failed job logs. It does not rerun CI or file issues. A human decides what to change.")
    a("")
    c = facts.get("pytest_counts")
    if c:
        a("## Counts (from pytest summary in the failed job log)")
        a(f"- Failed: {c['failed']}. Passed: {c['passed']}. Skipped: {c['skipped']}. Errors: {c['errors']}.")
        a("")
    tests = facts.get("failed_tests") or []
    a("## Failed tests")
    if not tests:
        invisible = [s for s in facts.get("log_status") or [] if s.get("logs") != "ok"]
        if facts["failed_job_count"] == 0:
            a("- No job on this run has conclusion `failure`. Check cancelled jobs below.")
        elif invisible:
            a("- Failed jobs were visible, but job logs were not, so test names could not be read.")
        else:
            a("- Logs were visible, but no named test failure (pytest/go/jest/unittest) was parsed. See ci-failure for the failing step.")
    else:
        a("| Test | Job | Error |")
        a("|---|---|---|")
        for t in tests:
            err = (t.get("error") or "").replace("|", "\\|")
            loc = t.get("nodeid") or t.get("name")
            if t.get("line") and t.get("file") and f":{t['line']}" not in loc:
                loc = f"{loc} (line {t['line']})"
            a(f"| `{loc}` | {t.get('job') or ''} | {err} |")
    a("")
    a("## Jobs")
    a(f"- Failed jobs: {facts['failed_job_count']}. Cancelled jobs: {facts['cancelled_job_count']}.")
    for j in facts.get("jobs") or []:
        if j["conclusion"] in ("failure", "cancelled", "timed_out"):
            steps = ", ".join(f"{s['name']} ({s['conclusion']})" for s in j.get("failed_or_cancelled_steps") or [])
            a(f"- **{j['name']}** — {j['conclusion']}" + (f"; steps: {steps}" if steps else "") + (f" — {j['html_url']}" if j.get("html_url") else ""))
    a("")
    a("## First action (from the evidence only)")
    if tests:
        t = tests[0]
        a(f"- Start with `{t.get('nodeid') or t.get('name')}`" + (f" in `{t['file']}`" if t.get("file") else "") + ".")
        if t.get("error"):
            a(f"- Error from the log: `{t['error']}`.")
        title = run.get("display_title") or ""
        if title:
            a(f"- GitHub's display title for the run is {title!r}. Treat any link to a PR change as a hypothesis until you read the diff.")
    else:
        a("- No named test was parsed. Use the ci-failure skill on this same run to classify the failing step.")
    a("")
    a("## Rules")
    a("- Do not call a failure a flake unless this report shows mixed results for the same test. A single failed run is not enough.")
    a("- Cancelled jobs after a sibling failure are recorded as cancelled, not as extra test failures.")
    a("- Counts and names come from the logs. If logs are not visible, say so.")
    a("")
    return "\n".join(lines) + "\n"


SELF_TEST_LOG = """
============================= test session starts ==============================
collected 1421 items
tests/test_exceptions.py .F.
=================================== FAILURES ===================================
_______________________ test_httpcore_exception_mapping ________________________
    def test_httpcore_exception_mapping(server: TestServer) -> None:
        impossible_port = 123456
        with pytest.raises(httpx.ConnectError):
>           httpx.get(server.url.copy_with(port=impossible_port))
tests/test_exceptions.py:45:
E           httpx.InvalidURL: Invalid port: '123456'
httpx/_urlparse.py:414: InvalidURL
=========================== short test summary info ============================
SKIPPED [1] tests/client/test_auth.py:273: netrc files without a password are valid from Python >= 3.11
================== 1 failed, 1419 passed, 1 skipped in 4.48s ===================
"""


def self_test():
    c = pytest_counts(SELF_TEST_LOG)
    assert c == {"failed": 1, "passed": 1419, "skipped": 1, "errors": 0}, c
    fails = parse_named_failures(SELF_TEST_LOG)
    assert len(fails) == 1, fails
    f = fails[0]
    assert f["name"] == "test_httpcore_exception_mapping", f
    assert f["file"] == "tests/test_exceptions.py", f
    assert f["line"] == 45, f
    assert "InvalidURL" in (f["error"] or ""), f
    assert f["nodeid"] == "tests/test_exceptions.py::test_httpcore_exception_mapping", f
    print("self-test: 4 checks passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo", nargs="?")
    ap.add_argument("--run", help="Actions run id or URL")
    ap.add_argument("-o", "--out", default="-")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.repo or "/" not in args.repo.strip("/"):
        sys.exit("usage: test_triage.py owner/repo [--run ID] [-o out/]")
    facts = collect(args.repo.strip("/"), parse_run_ref(args.run))
    md = render(facts)
    if args.out == "-":
        sys.stdout.write(md)
        return
    os.makedirs(args.out, exist_ok=True)
    # do not write full logs; excerpts are already in facts
    with open(os.path.join(args.out, "facts.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(os.path.join(args.out, "TRIAGE.md"), "w", encoding="utf-8") as f:
        f.write(md)
    if facts.get("excerpts"):
        with open(os.path.join(args.out, "excerpt.txt"), "w", encoding="utf-8") as f:
            for ex in facts["excerpts"]:
                f.write(f"# {ex['job']}\n{ex['excerpt']}\n\n")
    print(f"wrote {args.out}/TRIAGE.md ({len(facts.get('failed_tests') or [])} named test failure(s))", file=sys.stderr)


if __name__ == "__main__":
    main()
