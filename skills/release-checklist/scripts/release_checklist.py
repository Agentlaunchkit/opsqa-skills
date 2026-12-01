#!/usr/bin/env python3
"""Build an evidence-backed pre-release checklist for a public GitHub repo.

Usage: release_checklist.py owner/repo [-o out/]
Uses the public GitHub REST API. Set GITHUB_TOKEN to raise the rate limit (optional).
Every number comes from the API. Missing data is recorded as "not visible", never as a pass.
The script does not tag, release, comment, or merge.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
UA = "opsqa-skills"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


def human_date(iso):
    if not iso:
        return None
    dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(datetime.timezone.utc)
    return dt.strftime("%b %d, %Y").replace(" 0", " ")


def iso_now():
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def token():
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def get(path, params=None, optional=False):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": UA})
    tok = token()
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if optional or e.code in (404, 422):
            return None
        if e.code == 403:
            sys.exit("GitHub API rate limit or forbidden. Set GITHUB_TOKEN and retry.")
        raise


def search_count(query):
    data = get("/search/issues", {"q": query, "per_page": 5})
    if not data:
        return {"total": None, "visible": "not visible", "items": []}
    items = []
    for it in data.get("items", [])[:5]:
        labels = [l.get("name") for l in it.get("labels", []) if l.get("name")]
        items.append({
            "number": it["number"],
            "title": it["title"],
            "html_url": it["html_url"],
            "labels": labels,
            "created_at": it.get("created_at"),
            "created_date": human_date(it.get("created_at")),
        })
    return {"total": data.get("total_count", 0), "visible": "ok", "items": items}


def verdict_from(facts):
    """Transparent rules. If a signal is missing, it cannot vote GO."""
    reasons = []
    no_go = []
    risks = []

    ci = facts.get("default_branch_ci") or {}
    if ci.get("visible") == "no_workflows":
        risks.append("No GitHub Actions workflows were visible, so CI status is unknown.")
    elif ci.get("visible") != "ok" or not ci.get("latest_push_run"):
        risks.append("Latest default-branch push CI run is not visible.")
    else:
        conclusion = ci["latest_push_run"].get("conclusion")
        url = ci["latest_push_run"].get("html_url")
        if conclusion == "failure":
            no_go.append(f"Latest default-branch push CI failed ({url}).")
        elif conclusion != "success":
            risks.append(f"Latest default-branch push CI conclusion is {conclusion!r}, not success ({url}).")
        else:
            reasons.append(f"Latest default-branch push CI succeeded ({url}).")

    sec = facts.get("open_security_issues") or {}
    if sec.get("visible") != "ok":
        risks.append("Open security-labeled issues are not visible.")
    elif sec.get("total"):
        no_go.append(f"{sec['total']} open issue(s) labeled security or vulnerability.")
    else:
        reasons.append("No open issues labeled security or vulnerability.")

    bugs = facts.get("open_bug_issues") or {}
    if bugs.get("visible") != "ok":
        risks.append("Open bug-labeled issues are not visible.")
    elif bugs.get("total"):
        risks.append(f"{bugs['total']} open issue(s) labeled bug.")
    else:
        reasons.append("No open issues labeled bug.")

    rel = facts.get("latest_release") or {}
    if not rel.get("tag_name"):
        risks.append("No latest release was visible.")
    else:
        ahead = facts.get("commits_since_release") or {}
        n = ahead.get("ahead_by")
        if n is None:
            risks.append("Commit distance since the latest release is not visible.")
        elif n > 0:
            risks.append(f"{n} unreleased commit(s) on the default branch since {rel['tag_name']}.")
        else:
            reasons.append(f"Default branch matches latest release {rel['tag_name']}.")

    if no_go:
        verdict = "NO-GO"
        reasons = no_go + risks
    elif risks:
        verdict = "GO WITH RISKS"
        reasons = risks + reasons
    else:
        verdict = "GO"
    return verdict, reasons


def collect(repo):
    d = get(f"/repos/{repo}")
    if not d:
        sys.exit(f"repo not found: {repo}")
    default = d["default_branch"]
    rel = get(f"/repos/{repo}/releases/latest", optional=True) or {}
    tag = rel.get("tag_name")
    ahead = {"ahead_by": None, "behind_by": None, "html_url": None, "commits": [], "visible": "not visible"}
    if tag:
        cmp_ = get(f"/repos/{repo}/compare/{urllib.parse.quote(tag)}...{urllib.parse.quote(default)}", optional=True)
        if cmp_:
            commits = []
            for c in (cmp_.get("commits") or [])[-15:]:
                msg = (c.get("commit") or {}).get("message") or ""
                commits.append({
                    "sha": c["sha"][:10],
                    "message": msg.splitlines()[0][:200],
                    "date": human_date((c.get("commit") or {}).get("author", {}).get("date") or c.get("commit", {}).get("committer", {}).get("date")),
                })
            ahead = {
                "ahead_by": cmp_.get("ahead_by"),
                "behind_by": cmp_.get("behind_by"),
                "html_url": cmp_.get("html_url"),
                "commits": commits,
                "visible": "ok",
            }

    workflows = get(f"/repos/{repo}/actions/workflows", optional=True)
    wf_list = []
    if workflows and "workflows" in workflows:
        for w in workflows["workflows"]:
            path = w.get("path") or ""
            # Skip GitHub-managed dynamic workflows; they are not the project's release CI.
            if w.get("state") == "active" and path.startswith(".github/"):
                wf_list.append({"name": w.get("name"), "path": path, "html_url": w.get("html_url")})

    runs = get(f"/repos/{repo}/actions/runs", {"branch": default, "event": "push", "per_page": 10}, optional=True)
    latest_push = None
    if runs and runs.get("workflow_runs"):
        for run in runs["workflow_runs"]:
            if run.get("status") == "completed":
                latest_push = {
                    "id": run["id"],
                    "name": run.get("name"),
                    "conclusion": run.get("conclusion"),
                    "html_url": run.get("html_url"),
                    "head_sha": (run.get("head_sha") or "")[:10],
                    "created_at": run.get("created_at"),
                    "created_date": human_date(run.get("created_at")),
                    "path": run.get("path"),
                }
                break
    if not wf_list and not latest_push:
        ci = {"visible": "no_workflows" if workflows is not None else "not visible", "workflows": [], "latest_push_run": None}
    else:
        ci = {"visible": "ok" if (wf_list or latest_push) else "not visible", "workflows": wf_list, "latest_push_run": latest_push}

    facts = {
        "repo": d["full_name"],
        "url": d["html_url"],
        "description": d.get("description") or "",
        "default_branch": default,
        "stars": d.get("stargazers_count"),
        "forks": d.get("forks_count"),
        "license": ((d.get("license") or {}).get("spdx_id") if (d.get("license") or {}).get("spdx_id") not in (None, "NOASSERTION") else None),
        "pushed_at": d.get("pushed_at"),
        "pushed_date": human_date(d.get("pushed_at")),
        "latest_release": {
            "tag_name": rel.get("tag_name"),
            "name": rel.get("name"),
            "published_at": rel.get("published_at"),
            "published_date": human_date(rel.get("published_at")),
            "html_url": rel.get("html_url"),
            "draft": rel.get("draft"),
            "prerelease": rel.get("prerelease"),
        } if tag else {},
        "commits_since_release": ahead,
        "default_branch_ci": ci,
        "open_issues_excluding_prs": search_count(f"repo:{d['full_name']} is:issue state:open"),
        "open_bug_issues": search_count(f"repo:{d['full_name']} is:issue state:open label:bug"),
        "open_security_issues": search_count(f"repo:{d['full_name']} is:issue state:open (label:security OR label:vulnerability)"),
        "open_pull_requests": search_count(f"repo:{d['full_name']} is:pr state:open"),
        "fetched_on": human_date(iso_now()),
        "fetched_on_iso": iso_now(),
        "source": "GitHub REST API",
    }
    verdict, reasons = verdict_from(facts)
    facts["verdict"] = verdict
    facts["verdict_reasons"] = reasons
    return facts


def render(facts):
    lines = []
    a = lines.append
    a(f"# Release checklist: {facts['repo']}")
    a("")
    a(f"**Verdict: {facts['verdict']}**")
    a("")
    a("This is a recommendation from public GitHub signals. It is not a ship decision. A human decides.")
    a(f"Facts fetched {facts['fetched_on']} UTC from the GitHub REST API. Counts go stale.")
    a("")
    a("## Why")
    for r in facts["verdict_reasons"]:
        a(f"- {r}")
    a("")
    a("## Repo")
    a(f"- URL: {facts['url']}")
    if facts.get("description"):
        a(f"- Description: {facts['description']}")
    a(f"- Default branch: `{facts['default_branch']}`")
    a(f"- Stars: {facts['stars']} (snapshot)")
    a(f"- License: {facts['license'] or 'not visible'}")
    a(f"- Last push: {facts.get('pushed_date') or 'not visible'}")
    a("")
    rel = facts.get("latest_release") or {}
    a("## Latest release")
    if rel.get("tag_name"):
        a(f"- {rel['tag_name']}" + (f" ({rel['name']})" if rel.get("name") and rel['name'] != rel['tag_name'] else ""))
        a(f"- Published: {rel.get('published_date')}")
        a(f"- URL: {rel.get('html_url')}")
        if rel.get("prerelease"):
            a("- This latest release is marked prerelease.")
    else:
        a("- No latest release was visible.")
    ahead = facts.get("commits_since_release") or {}
    a("")
    a("## Unreleased commits on the default branch")
    if ahead.get("visible") != "ok":
        a("- Not visible.")
    else:
        a(f"- Ahead by {ahead['ahead_by']}, behind by {ahead['behind_by']}.")
        if ahead.get("html_url"):
            a(f"- Compare: {ahead['html_url']}")
        for c in ahead.get("commits") or []:
            a(f"- `{c['sha']}` {c['message']}" + (f" ({c['date']})" if c.get("date") else ""))
    ci = facts.get("default_branch_ci") or {}
    a("")
    a("## Default-branch CI")
    if ci.get("workflows"):
        a("Active workflows:")
        for w in ci["workflows"]:
            a(f"- {w['name']} (`{w['path']}`)")
    run = ci.get("latest_push_run")
    if run:
        a(f"- Latest completed push run: {run['name']} — **{run['conclusion']}** on {run.get('created_date')} (`{run.get('head_sha')}`)")
        a(f"- {run['html_url']}")
    elif ci.get("visible") == "no_workflows":
        a("- No GitHub Actions workflows were visible.")
    else:
        a("- Latest push run is not visible.")
    a("")
    a("## Open issues and pull requests")
    iss = facts.get("open_issues_excluding_prs") or {}
    a(f"- Open issues (excluding PRs): {iss.get('total') if iss.get('visible')=='ok' else 'not visible'}")
    bugs = facts.get("open_bug_issues") or {}
    a(f"- Open issues labeled `bug`: {bugs.get('total') if bugs.get('visible')=='ok' else 'not visible'}")
    for it in bugs.get("items") or []:
        a(f"  - #{it['number']} {it['title']} ({it.get('created_date')}) — {it['html_url']}")
    sec = facts.get("open_security_issues") or {}
    a(f"- Open issues labeled `security` or `vulnerability`: {sec.get('total') if sec.get('visible')=='ok' else 'not visible'}")
    for it in sec.get("items") or []:
        a(f"  - #{it['number']} {it['title']} — {it['html_url']}")
    prs = facts.get("open_pull_requests") or {}
    a(f"- Open pull requests: {prs.get('total') if prs.get('visible')=='ok' else 'not visible'}")
    a("")
    a("## Rules used")
    a("- **NO-GO** if the latest default-branch push CI failed, or any open issue is labeled security or vulnerability.")
    a("- **GO WITH RISKS** if CI is missing or not green, bug-labeled issues are open, or there are unreleased commits / no latest release.")
    a("- **GO** only when those signals are visible and clean.")
    a("- Signals that cannot be read are risks, never a pass. The script does not tag or publish a release.")
    a("")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo")
    ap.add_argument("-o", "--out", default="-")
    args = ap.parse_args()
    if "/" not in args.repo.strip("/"):
        sys.exit("usage: release_checklist.py owner/repo")
    facts = collect(args.repo.strip("/"))
    md = render(facts)
    if args.out == "-":
        sys.stdout.write(md)
        return
    os.makedirs(args.out, exist_ok=True)
    facts_path = os.path.join(args.out, "facts.json")
    md_path = os.path.join(args.out, "CHECKLIST.md")
    with open(facts_path, "w", encoding="utf-8") as f:
        json.dump(facts, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {md_path} and {facts_path} (verdict: {facts['verdict']})", file=sys.stderr)


if __name__ == "__main__":
    main()
