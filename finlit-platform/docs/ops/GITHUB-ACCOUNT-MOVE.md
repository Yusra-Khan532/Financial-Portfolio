# Moving the repository to a new GitHub account (planned for about April–May 2027)

Decision of 28 Nov 2026: stay on `Yusra-Khan532/Financial-Portfolio` for now, with GitHub Pro on that account for more Actions capacity, and
move to a company-owned GitHub account or organisation in 4 to 5 months, once things are stable. This page lists **every place the
repository or its owner is wired in** (searched 28 Nov 2026), and the order to change them so the live site never stops deploying.

## Why the move needs care

The live server pulls code and images from GitHub by itself (`deploy/aws/auto-deploy.sh`, every few minutes). It reads three things:

- the commit on `main`;
- whether that commit's checks are green (GitHub API);
- the prebuilt image (`ghcr.io/…/finlit-app:<commit>`).

If any of these points at the old place after the move, deploys stop or fall back to slow local builds.

## Use GitHub's "Transfer repository", not a new empty repository

Settings → General → Danger zone → Transfer ownership.

A transfer keeps all of these, and GitHub redirects old web, `git` and API URLs to the new owner:

- history, branches, tags;
- issues and pull requests;
- Actions secrets and variables;
- Dependabot and branch rules.

A fresh repository would lose PR history and secrets, and break every link the team workspace holds.

**Redirects are a safety net, not the plan:** every reference below is still changed. A redirect stops working if a new repository is ever
created under the old name.

## Everything that names the repository or its owner

### A. Deploy path (change first, these keep the site deploying)

| Where | What | Change |
|---|---|---|
| `.github/workflows/platform-image.yml` (lines 3, 46, 47) | The image is published as `ghcr.io/yusra-khan532/finlit-app` | `ghcr.io/<new-owner>/finlit-app` (lower case). The workflow logs in with `secrets.GITHUB_TOKEN`, so no new secret is needed. |
| GitHub Packages: `finlit-app` | Container images **do not move** with a repository transfer | After the first build in the new home, set the new package's visibility (public, as now) and link it to the repository. Keep the old package until the server has pulled from the new one. |
| `deploy/aws/deploy.sh` line 220 | `PREBUILT_REPO_DEFAULT="ghcr.io/yusra-khan532/finlit-app"` | The new image path |
| `deploy/aws/deploy.sh` line 24 | `REPO_URL` default | The new clone URL |
| `deploy/aws/auto-deploy.sh` line 53 | `REPO_URL` default; `CI_REPO` (line 56) is derived from it, so the checks gate asks the new repository | The new clone URL |
| `deploy/aws/install-auto-deploy.sh` lines 3, 17 | `REPO_URL` default written into the server's config | The new clone URL |
| `deploy/aws/test-prebuilt-image.sh` line 34 | Test expects the old image path | The new image path (CI runs this test) |
| **On the server** `/opt/finlit/auto-deploy.conf` | May hold `REPO_URL` / `CI_REPO` / `PREBUILT_REPO` overrides | Edit or remove them so the new defaults apply |
| **On the server** `/opt/finlit/src` | The clone's `origin` remote | `git -C /opt/finlit/src remote set-url origin https://github.com/<new-owner>/<repo>.git` |

### B. GitHub settings to check right after the transfer

| Item | Note |
|---|---|
| Actions secrets: `MONITOR_INGEST_KEY`, `RESEND_API_KEY` (used by `platform-uptime.yml`) | Move with a transfer; confirm they are listed. If a new repository is created instead, add them again. |
| Actions variables: `FINLIT_SITE_URL`, `ALERT_EMAIL_TO` (optional, `platform-uptime.yml`) | Same |
| Actions enabled, workflow permissions (read, plus packages: write for the image job) | Settings → Actions → General |
| Plan and Actions capacity | The new owner needs its own paid plan if more than the free concurrency is needed (Free 20, Pro 40 and Team 60 jobs at once, per GitHub's documentation; check the current figures) |
| Budget at $0 with "usage blocked" | Public-repository Actions minutes are free; keep the $0 budget so nothing is ever charged by surprise |
| Branch protection / rulesets on `main` | Confirm they moved |
| Dependabot (`.github/dependabot.yml`) | Moves with the repository; confirm PRs still open |
| CodeQL (`codeql.yml`) | Same |

### C. Access for people and tools (outside the repository)

| Who | What to do |
|---|---|
| Collaborators (e.g. `pranshukesavmishra`) | Re-invite them in the new owner's account, with the same roles |
| Claude GitHub App | Install it on the new account or organisation and grant it the repository, or no Claude session can push or open PRs |
| Claude Code environments | Each environment lists the repository; switch it to the new name |
| The founder's sync workflow (`pranshukesavmishra/finlit-platform`, `.github/workflows/sync-to-company.yml`, last used 5 Nov 2026) | Update its target if it is still used |
| Team workspace (workspace.finlitventures.com) | Old PR links keep working through GitHub's redirect; nothing required |

### D. Text and links (change in the same PR; not needed for deploys)

- `finlit-platform/CLAUDE.md` ("Source of truth" and "Always give the direct link")
- `docs/MAINTAINER-MAP.md` (also links here, see "Fragile points")
- `docs/TASK-PROMPT.md`
- `docs/AWS-DEPLOY.md`
- `docs/TEAM-DEPLOY.md`
- `docs/MONITORING.md` (where to add secrets)
- `docs/COMPANY-HANDOVER.md`
- `docs/HANDOVER-TRADING-LAB.md`
- `docs/handover/task-183/README.md`
- `docs/prism/CONTRACT.md`
- `docs/prism/COVERAGE.md`
- `docs/current-site-inventory.md`
- `docs/search-growth/PLAN.md`
- `docs/search-growth/MASTER-PROMPT.md`
- `deploy/aws/README.md`
- `frontend/public/.well-known/security.txt` (the security policy link: public, change it)
- Code comments that only cite history (`frontend/src/lib/prism.ts`, `frontend/src/lib/api.ts`): optional
- `backend/tests/test_monitoring.py` line 166: a sample URL in a test; optional

To re-check the list on the day:

```
git grep -niE "yusra-khan532|ghcr\.io|github\.com/Yusra" -- . ':!**/package-lock.json'
```

## Order on the day (each step checked before the next)

1. **Prepare one PR before the transfer** with sections A and D changed to the new names, with its checks green. **Do not merge it yet:**
   merged before the move, the server would look for an image and a repository that do not exist.
2. **Transfer** the repository (owner's browser).
3. **Merge the PR from step 1** in the new home; wait for `platform-image` to publish `ghcr.io/<new-owner>/finlit-app:<commit>`; make the
   package public.
4. **On the server:** edit `/opt/finlit/auto-deploy.conf` if it overrides any of the names, and set the clone's remote (section A). Then run:

   ```
   bash /opt/finlit/src/finlit-platform/deploy/aws/auto-deploy.sh status
   ```

   It must show the new repository in the checks gate.
5. **Watch one deploy:** `/api/health` shows the new commit and `/api/jobs/status` stays healthy.
6. Section B and C items; then delete the old package after a week.
