# The FinLit plugin for ChatGPT (OpenAI's plugin directory)

**On hold since 21 Dec 2026:** the server answers administrators only until its plan is decided (the owner, task #905). Do not upload this package.

This folder is the package uploaded at platform.openai.com > Plugins ("Upload new or existing plugin"). It covers task #678 (S10) and is
used in the founder's browser prompt P6 part B. The package connects ChatGPT to FinLit's read-only connector at
`https://finlitventures.com/mcp`. There is no sign-in, and no secret is in the package.

| File | What it is |
|---|---|
| `plugin.json` | The manifest (Agent Plugins 1.0.0). It holds the listing (`extensions.com.openai.interface`), the getting-started skill, the 5 positive and 3 negative review cases, and the release notes. |
| `mcp.json` | The one connector: streamable HTTP at `/mcp`, with `auth.type` `none` |
| `skills/get-started/SKILL.md` | What FinLit is, with three example questions. It runs after the plugin is added. |
| `skills/company-snapshot/SKILL.md` | A factual company snapshot from the tools. It describes and never advises. |
| `build.sh` | Makes `finlit-openai-plugin-<version>.zip`. The icons are copied from `frontend/public/` (`icon-512.png` as the logo, `icon-192.png` as the small icon). |

Build: `sh deploy/openai-plugin/build.sh /some/folder`. The ZIP goes into that folder (default: `deploy/openai-plugin/dist/`, which git
ignores).

`backend/tests/test_openai_plugin_678.py` checks OpenAI's upload limits:
- the field lengths and the category;
- HTTPS addresses that are public pages of the site;
- brand colours with at least 2:1 contrast;
- 5 + 3 review cases that name real tools;
- the skills' front matter;
- the ZIP layout, square icons, and no email address or key in the package.

## What the upload still needs from the founder (P6 part B)

- **Verified identity.** Choose the verified developer identity on upload; the directory shows that name. The organisation's identity
  verification is in the Platform organization settings.
- **Domain check.** After the upload, open MCPs > Connect, enter `https://finlitventures.com/mcp` with no authentication, and copy the token
  OpenAI shows. Claude Code puts it in `frontend/public/.well-known/openai-apps-challenge` (one line, the token only). After the deploy, press
  "Verify Domain".
- **Demo recording.** A short video of the five positive cases, at a link the reviewers can open (`review.demo_recording_url`). It is added
  in the dashboard's review details.
- **Tool scan and test cases.** Run the five positive cases on the test account before submitting.

## A new version

Raise `version` in `plugin.json` (OpenAI refuses an unchanged version), update `publication.release_notes`, build and upload again.
`get_finlit_score` is left out of the review cases: to a visitor without a plan it answers that FinLit Prism needs a plan.
