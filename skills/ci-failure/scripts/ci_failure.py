#!/usr/bin/env python3
"""Classify the first failed step of a public GitHub Actions run.

Usage: ci_failure.py owner/repo [--run ID|URL] [-o out/]
       ci_failure.py --self-test

Unlike test-triage (which lists named test failures), this skill names the
failing job and step, quotes the first causal error, and classifies the
failure (test, lint, build, dependency, permissions, timeout, checkout,
cancelled-cascade, or unknown). It does not rerun jobs or push fixes.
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

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z (.*)$")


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
    for pr in data:
        out.append({"number": pr.get("number"), "url": pr.get("html_url"), "title": pr.get("title")})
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


def strip_log_line(line):
    line = ANSI.sub("", line.replace("\ufeff", "")).rstrip("\n")
    m = TS.match(line)
    return m.group(1) if m else line


def clean_log(text):
    return "\n".join(strip_log_line(l) for l in text.splitlines())


def decode_job_logs(blob):
    if not blob:
        return None
    if blob.startswith(b"PK"):
        texts = []
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for name in z.namelist():
                texts.append(z.read(name).decode("utf-8", "replace"))
        return "\n".join(texts)
    return blob.decode("utf-8", "replace")


def first_error_excerpt(text, limit=25):
    lines = text.splitlines()
    idx = None
    for i, line in enumerate(lines):
        if re.match(r"=+\s*FAILURES\s*=+", line) or line.startswith("##[error]") or line.startswith("--- FAIL:"):
            idx = i
            break
    if idx is None:
        for i, line in enumerate(lines):
            if re.search(r"\b(ERROR|Error|FAILED|Fatal|panic:|E: )\b", line) and "Collecting " not in line:
                idx = i
                break
    if idx is None:
        return None
    # Start on the FAILURES / error marker. Keep going until the exception
    # line and a little trailing context are included, or the job error ends.
    start = idx
    chunk = []
    cap = 80
    seen_exception = False
    trailing = 0
    for line in lines[start:start + cap]:
        if line.startswith("Post job cleanup"):
            break
        chunk.append(line)
        if line.startswith("E ") or line.startswith("##[error]") or re.match(r"=+\s*\d+ failed", line):
            seen_exception = True
        if seen_exception:
            trailing += 1
            if trailing >= 8:
                break
    return "\n".join(chunk).strip()


def classify(step_name, conclusion, excerpt, annotations):
    """Return (class, evidence). Never returns 'flake' from a single run."""
    name = (step_name or "").lower()
    text = (excerpt or "") + "\n" + "\n".join((a or "") for a in annotations)
    low = text.lower()

    if conclusion == "cancelled":
        return "cancelled-cascade", "Job or step conclusion is cancelled. Often a sibling job failed first; confirm before treating this as the cause."
    if conclusion == "timed_out" or re.search(r"\b(timed? ?out|timeout expired)\b", low):
        return "timeout", "The job or log used a timeout conclusion or message."
    if re.search(r"permission denied|not authorized|403 forbidden|access denied|missing (permissions|credentials)|secret .* not", low):
        return "permissions", "The error text mentions permissions, authorization, or missing credentials."
    if (
        re.search(r"\bcheckout\b", name)
        or re.search(r"fatal: repository not found|could not resolve ref|error checking out", low)
    ):
        return "checkout", "The failing step name is a checkout, or the log shows a git checkout error."
    if re.search(r"(could not find a version that satisfies|npm err!|pip(?:env)? install.*error|yarn (?:install )?failed|failed to resolve|package not found)", low) or re.search(r"\b(install dependencies|pip install|npm ci|bundle install)\b", name):
        # only if the step failed during install, not merely because a later test mentions pip
        if re.search(r"install|dependenc|requirements|package", name) or re.search(r"could not find a version|npm err!|failed to resolve", low):
            return "dependency", "The failing step or error is a package install / resolution failure."
    if re.search(r"\b(lint|ruff|eslint|flake8|pylint|rubocop|fmt|format check)\b", name):
        return "lint", f"The failing step name is {step_name!r}."
    if re.search(r"\b(build|compile|tsc|webpack|gradle|mvn|cargo build)\b", name) and not re.search(r"\btest\b", name):
        return "build", f"The failing step name is {step_name!r}."
    if (
        re.search(r"\b(test|pytest|jest|phpunit|rspec|go test)\b", name)
        or re.search(r"(test session starts|FAILURES|--- FAIL: |FAILED \S+::|short test summary)", text)
    ):
        return "test", "The failing step name or log shows a test runner."
    if conclusion == "failure":
        return "unknown", "A step failed, but the class is not clear from the step name and the excerpt. Do not invent one."
    return "unknown", "Not enough evidence to classify this failure."


def latest_failed_run(repo):
    data = get(f"/repos/{repo}/actions/runs", {"status": "failure", "per_page": 15})
    if not data or not data.get("workflow_runs"):
        return None
    for run in data["workflow_runs"]:
        if run.get("status") == "completed" and run.get("conclusion") == "failure":
            return run
    return None


def collect(repo, run_id=None):
    info = get(f"/repos/{repo}")
    if not info:
        sys.exit(f"repo not found: {repo}")
    repo = info["full_name"]
    if run_id:
        run = get(f"/repos/{repo}/actions/runs/{run_id}")
        chosen_how = "requested run id"
        if not run:
            sys.exit(f"run not found: {run_id}")
    else:
        run = latest_failed_run(repo)
        chosen_how = "latest failed completed run"
        if not run:
            sys.exit(f"no failed Actions runs were visible for {repo}")

    jobs_data = get(f"/repos/{repo}/actions/runs/{run['id']}/jobs", {"per_page": 100}, optional=True)
    raw_jobs = (jobs_data or {}).get("jobs") or []
    jobs = []
    first_failed = None
    for job in raw_jobs:
        steps = []
        first_bad_step = None
        for st in job.get("steps") or []:
            rec = {"name": st.get("name"), "conclusion": st.get("conclusion"), "number": st.get("number")}
            steps.append(rec)
            if first_bad_step is None and st.get("conclusion") in ("failure", "timed_out"):
                first_bad_step = rec
        rec_job = {
            "id": job["id"],
            "name": job.get("name"),
            "conclusion": job.get("conclusion"),
            "html_url": job.get("html_url"),
            "started_at": job.get("started_at"),
            "completed_at": job.get("completed_at"),
            "steps": steps,
            "first_failed_step": first_bad_step,
        }
        jobs.append(rec_job)
        if first_failed is None and job.get("conclusion") == "failure":
            first_failed = rec_job

    annotations = []
    excerpt = None
    logs_visible = False
    if first_failed:
        anns = get(f"/repos/{repo}/check-runs/{first_failed['id']}/annotations", optional=True)
        if isinstance(anns, list):
            for a in anns:
                if a.get("annotation_level") in ("failure", "warning") and a.get("message"):
                    annotations.append({
                        "level": a.get("annotation_level"),
                        "message": a["message"].strip()[:500],
                        "path": a.get("path"),
                    })
        blob = get_bytes(f"/repos/{repo}/actions/jobs/{first_failed['id']}/logs", optional=True)
        if blob:
            logs_visible = True
            excerpt = first_error_excerpt(clean_log(decode_job_logs(blob) or ""))

    step = (first_failed or {}).get("first_failed_step") or {}
    classification, evidence = classify(
        step.get("name"),
        (step.get("conclusion") or (first_failed or {}).get("conclusion")),
        excerpt,
        [a["message"] for a in annotations if a.get("level") == "failure"],
    )

    cancelled = [j["name"] for j in jobs if j["conclusion"] == "cancelled"]
    prs = [{"number": p.get("number"), "url": p.get("html_url"), "title": p.get("title")} for p in (run.get("pull_requests") or [])]
    if not prs:
        prs = pulls_for_sha(repo, run.get("head_sha"))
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
        "jobs": [{"id": j["id"], "name": j["name"], "conclusion": j["conclusion"], "html_url": j["html_url"], "first_failed_step": j.get("first_failed_step")} for j in jobs],
        "first_failed_job": None if not first_failed else {
            "id": first_failed["id"],
            "name": first_failed["name"],
            "conclusion": first_failed["conclusion"],
            "html_url": first_failed["html_url"],
            "first_failed_step": first_failed.get("first_failed_step"),
        },
        "pull_requests": prs,
        "cancelled_job_names": cancelled,
        "annotations": annotations,
        "logs_visible": logs_visible,
        "excerpt": excerpt,
        "classification": classification,
        "classification_evidence": evidence,
        "fetched_on": human_date(utc_iso()),
        "fetched_on_iso": utc_iso(),
        "source": "GitHub REST API + job logs",
    }
    return facts


def render(facts):
    lines = []
    a = lines.append
    run = facts["run"]
    a(f"# CI failure: {facts['repo']}")
    a("")
    a(f"Run: [{run['name']} #{run['id']}]({run['html_url']}) — **{run['conclusion']}**")
    a(f"Event: `{run.get('event')}` on `{run.get('head_branch')}` (`{(run.get('head_sha') or '')[:10]}`)")
    a(f"Started: {run.get('created_date')} UTC. Facts fetched {facts['fetched_on']} UTC.")
    if run.get("display_title"):
        a(f"Display title (from GitHub): {run['display_title']}")
    if facts.get("pull_requests"):
        prs = ", ".join(
            f"#{p['number']}" + (f" ({p['url']})" if p.get("url") else "")
            for p in facts["pull_requests"]
        )
        a(f"Linked PRs: {prs}")
    a("")
    a("This report classifies the first failed job/step. It does not rerun CI, comment, or push a fix.")
    a("")
    a(f"## Classification: `{facts['classification']}`")
    a(facts["classification_evidence"])
    a("")
    ff = facts.get("first_failed_job")
    a("## First failed job")
    if not ff:
        a("- No job with conclusion `failure` was visible.")
    else:
        a(f"- Job: **{ff['name']}** — {ff['conclusion']} — {ff.get('html_url')}")
        step = ff.get("first_failed_step") or {}
        if step:
            a(f"- First failed or timed-out step: **{step.get('name')}** ({step.get('conclusion')})")
        else:
            a("- No failed step name was visible on that job.")
    if facts.get("cancelled_job_names"):
        a(f"- Cancelled jobs (likely cascade): {', '.join(facts['cancelled_job_names'])}.")
    a("")
    a("## Error excerpt")
    if facts.get("excerpt"):
        a("```")
        a(facts["excerpt"])
        a("```")
    elif not facts.get("logs_visible"):
        a("- Job logs were not visible, so there is no log excerpt.")
    else:
        a("- Logs were visible, but no error excerpt was parsed.")
    if facts.get("annotations"):
        a("")
        a("Annotations on the failed job:")
        for ann in facts["annotations"]:
            a(f"- ({ann['level']}) {ann['message']}")
    a("")
    a("## Next action (draft only)")
    cls = facts["classification"]
    if cls == "test":
        a("- Open the failing test output (see excerpt). The test-triage skill on this same run will list named tests.")
    elif cls == "dependency":
        a("- Reproduce the install command locally and compare lockfiles / required versions.")
    elif cls == "permissions":
        a("- Check the workflow `permissions:` block and any required secrets. Do not paste secret values.")
    elif cls == "timeout":
        a("- See whether the step is slow or stuck. Do not call it a flake from this single run.")
    elif cls == "cancelled-cascade":
        a("- Look at the first job that actually failed; cancelled jobs are usually fallout.")
    else:
        a("- Read the excerpt and the failing step name. If the class is `unknown`, collect more evidence before changing code.")
    a("- Do not call this a flake unless you have mixed results for the same job on the same commit.")
    a("")
    return "\n".join(lines) + "\n"


SELF_TEST_LOG = """
2026-11-29T20:33:45.3582065Z ##[group]Run scripts/test
2026-11-29T20:33:47.0489099Z ============================= test session starts ==============================
2026-11-29T20:33:51.1404500Z =================================== FAILURES ===================================
2026-11-29T20:33:51.1414298Z E           httpx.InvalidURL: Invalid port: '123456'
2026-11-29T20:33:51.1415263Z ================== 1 failed, 1419 passed, 1 skipped in 4.48s ===================
2026-11-29T20:33:51.3024612Z ##[error]Process completed with exit code 1.
2026-11-29T20:33:51.4000000Z Post job cleanup.
"""


def self_test():
    text = clean_log(SELF_TEST_LOG)
    ex = first_error_excerpt(text)
    assert "FAILURES" in ex, ex
    assert "InvalidURL" in ex, ex
    assert "Post job cleanup" not in ex, ex
    cls, ev = classify("Run tests", "failure", ex, ["Process completed with exit code 1."])
    assert cls == "test", (cls, ev)
    cls2, ev2 = classify("Install dependencies", "failure", "ERROR: Could not find a version that satisfies the requirement httpx==9.9.9", [])
    assert cls2 == "dependency", (cls2, ev2)
    cls3, ev3 = classify("Run tests", "cancelled", "", [])
    assert cls3 == "cancelled-cascade", (cls3, ev3)
    cls4, ev4 = classify(
        "Run tests",
        "failure",
        "============================= test session starts ==============================\n=================================== FAILURES ===================================\nE           httpx.InvalidURL: Invalid port: \'123456\'",
        ["Node.js 20 is deprecated. The following actions target Node.js 20 but are being forced to run on Node.js 24: actions/checkout@v4."],
    )
    assert cls4 == "test", (cls4, ev4)
    print("self-test: 6 checks passed")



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
        sys.exit("usage: ci_failure.py owner/repo [--run ID] [-o out/]")
    facts = collect(args.repo.strip("/"), parse_run_ref(args.run))
    md = render(facts)
    if args.out == "-":
        sys.stdout.write(md)
        return
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "facts.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(os.path.join(args.out, "REPORT.md"), "w", encoding="utf-8") as f:
        f.write(md)
    if facts.get("excerpt"):
        with open(os.path.join(args.out, "excerpt.txt"), "w", encoding="utf-8") as f:
            f.write(facts["excerpt"] + "\n")
    print(f"wrote {args.out}/REPORT.md (classification: {facts['classification']})", file=sys.stderr)


if __name__ == "__main__":
    main()
