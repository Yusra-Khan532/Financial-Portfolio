# Browser prompt: switch on the free-runner offload (the owner, 20 Dec 2026)

Why: the server stays at 2 GB (the owner's decision of 20 Dec 2026, UPGRADE-PLAN.md 5a, task #898), so heavy work runs on GitHub's free
runners. That needs two keys: `OFFLOAD_GH_TOKEN` (a GitHub token, on the server only) and `OFFLOAD_SECRET` (one shared secret, on the server
and in GitHub's Actions secrets). They unblock world-betas, factor-betas, analog-stats (on main) and our own writer (#1818) and the deep report
writer (#1889/#1890) once merged. Steps from docs/WORLD.md "Switching it on".

The prompt below is pasted into the browser assistant (signed in to GitHub as an admin of the repository, and to FinLit's Console). It never
reads, copies or reports a secret value: the owner copies the token and types the secret themselves. The server step (putting both in
`/opt/finlit/.env.aws` and recreating `app` and `jobs`) comes after, in the quiet gap 21:30-23:00 IST, one command at a time.

## The prompt (copy everything inside the block)

```text
You are helping the owner of the GitHub repository Yusra-Khan532/Financial-Portfolio switch on "offload" (heavy jobs run on GitHub Actions).
Rules for the whole task:
- NEVER read aloud, copy, screenshot, store or put in your report any token or secret value. When a token is shown, stop and let the owner copy it themselves.
- Change only what a step below says. If any page differs from what is described, or asks for anything else (billing, other repositories, organisation settings), stop and report it.
- Work one step at a time and note what you saw at each step.

STEP 1: Fine-grained token (for the server, name OFFLOAD_GH_TOKEN)
1. Go to https://github.com/settings/personal-access-tokens/new (GitHub > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token).
2. Token name: finlit-offload-dispatch. Description: FinLit server dispatches offload workflows (OFFLOAD_GH_TOKEN).
3. Resource owner: the account or organisation that owns Yusra-Khan532/Financial-Portfolio. If that owner is an organisation that needs approval for fine-grained tokens, say so in the report.
4. Expiration: the longest offered (or custom 1 year). Note the date.
5. Repository access: "Only select repositories" and pick Yusra-Khan532/Financial-Portfolio only.
6. Repository permissions: set "Actions" to "Read and write". Leave every other permission at "No access" ("Metadata: Read-only" is added by GitHub automatically; that is fine). Account permissions: none.
7. Click "Generate token". STOP HERE. Tell the owner: "Copy the token now into your password manager; it is shown once." Do not read it. Wait until the owner says it is copied.
8. Open the token's page and note: name, resource owner, repository, permissions, expiry, status (active or pending approval).

STEP 2: Repository Actions settings (read-only check)
1. Go to https://github.com/Yusra-Khan532/Financial-Portfolio/settings/actions
2. Note: whether Actions are allowed for this repository, and the "Workflow permissions" setting. Change nothing.
3. Go to https://github.com/Yusra-Khan532/Financial-Portfolio/actions and note whether these workflows are listed and enabled: offload-world-betas, offload-factor-betas, offload-analog-stats. Note any marked "disabled". Change nothing.

STEP 3: The shared secret in Actions secrets (name OFFLOAD_SECRET)
1. Go to https://github.com/Yusra-Khan532/Financial-Portfolio/settings/secrets/actions
2. Note the NAMES of the repository secrets already there (names only; GitHub never shows values). Is OFFLOAD_SECRET already listed?
3. If OFFLOAD_SECRET is NOT listed: click "New repository secret", type the name OFFLOAD_SECRET, then STOP. Tell the owner: "Paste your offload secret into the Secret box yourself: a random value of at least 32 characters, made by your password manager's generator and saved there, because the same value goes on the server tomorrow. Then click Add secret." Do not type, see or generate the value yourself. Wait until the owner says it is added, then confirm OFFLOAD_SECRET now appears in the list (name only).
4. If OFFLOAD_SECRET IS already listed, change nothing and say so (the owner must then use the same value on the server, or replace it there and here together).
5. Note whether a repository variable FINLIT_SITE_URL exists under the "Variables" tab (optional; the default is https://finlitventures.com). Change nothing.

STEP 4: FinLit Console (read-only check, signed in as an administrator at https://finlitventures.com)
1. Open Console > Data health > Offloaded work. Note what it says for the secret and the dispatch key (set or not set) and the state of each task listed (world betas, factor betas, analog stats). Change nothing; press no buttons.
2. Open Console > Data source (or the page where the announcements/filings source is chosen). Note which source Announcements uses now (FinEdge or FinLit Data) and whether a switch named filing_feed_bse exists and is on or off (Console > Data health > Features or the same page). Change nothing.

REPORT (plain text, no secrets), in this form:
- Step 1: token name / resource owner / repository / permissions / expiry / status / "owner confirmed copied: yes or no" / anything unexpected
- Step 2: Actions allowed / workflow permissions / the three offload workflows listed and enabled / anything disabled
- Step 3: secret names present before / OFFLOAD_SECRET added by the owner now, or already there / FINLIT_SITE_URL present or not
- Step 4: Offloaded work: secret set?, dispatch key set?, each task's state / Announcements source / filing_feed_bse on or off
- Anything that differed from these steps, with the page address
```

## After the report
The coordinator reads the report and gives the server step (one command at a time, in the ubuntu@ server window, 21:30-23:00 IST):
the two keys into `/opt/finlit/.env.aws`, then `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose up -d app jobs`
when `/api/jobs/status` shows no long job running, then Console > Data health > Offloaded work shows both keys set and the first run
goes out at 23:00 IST (or "Send to GitHub Actions now").
