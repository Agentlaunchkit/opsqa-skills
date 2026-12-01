---
name: release-checklist
description: Build an evidence-backed pre-release go / go-with-risks / no-go checklist for a GitHub repo from public API signals (latest release, unreleased commits, default-branch CI, open bugs and security issues). Use when the user asks if a repo is ready to ship, wants a release checklist, a go/no-go, or pre-release sign-off. Facts only; a human decides. Never tags or publishes a release.
license: MIT
---

# release-checklist

Produce one pre-release checklist for a public GitHub repo, using only verifiable API facts. Missing signals are risks, never a pass.

## When to use
- "Is this repo ready to release?" / "Write a release checklist / go-no-go for owner/repo"
- Before tagging, cutting a changelog, or asking a human to ship

## Steps
1. **Collect and render** (do not guess numbers):
   ```bash
   python3 scripts/release_checklist.py owner/repo -o out/
   ```
   Writes `out/CHECKLIST.md` and `out/facts.json`. Needs network access to `api.github.com`. Set `GITHUB_TOKEN` to raise the rate limit (optional).
2. **Read the checklist before handing it over:**
   - The verdict matches the "Rules used" section and the numbers in facts.json.
   - Every count has a source. If something is "not visible," leave it that way.
   - Dates are calendar dates (`Dec 1, 2026`), never "today" or "last week."
3. **Deliver** `CHECKLIST.md`, the fetch date, and a reminder that this is a recommendation, not a ship decision.

## Verdict rules (also printed in the checklist)
- **NO-GO** if the latest default-branch *push* CI run failed, or any open issue is labeled `security` or `vulnerability`.
- **GO WITH RISKS** if CI is missing or not green, bug-labeled issues are open, there is no latest release, or the default branch is ahead of that release.
- **GO** only when those signals are visible and clean.

The script does not inspect private branch-protection rules or secret scans it cannot see.

## Rules
- Facts only from the GitHub API, with the date they were read. Star counts and issue counts go stale.
- Do not tag, publish a release, merge, comment, or close issues unless the user explicitly asks for that exact action.
- Do not invent coverage percentages, "required checks," or severity for unlabeled issues.

## Examples
See `examples/encode-httpx/` and `examples/pallets-click/` for real checklists generated from [encode/httpx](https://github.com/encode/httpx) and [pallets/click](https://github.com/pallets/click) on Dec 1, 2026, each with the facts.json that produced it.
