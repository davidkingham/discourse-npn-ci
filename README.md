# discourse-npn-ci

A **meta-plugin used only for CI**. It has no runtime behavior and is **not meant
to run in production**.

Its [`about.json`](about.json) declares the five NPN plugins as test
`requiredPlugins`:

- discourse-npn-critique-reply
- discourse-npn-locations
- discourse-npn-revised-critique
- discourse-npn-submissions
- discourse-npn-weekly-challenge

Because of that, the `Plugin Tests` workflow clones and boots **all five plugins
together** against the latest Discourse core (`tests-passed`). This mirrors how
the production site actually runs them, catching breakage that only appears when
the plugins are enabled side-by-side — which the per-plugin CI in each repo
cannot see on its own.

## How it fits together

| Layer | Where | What it catches |
|-------|-------|-----------------|
| Per-plugin CI | each `discourse-npn-*` repo | that plugin alone vs `latest` + `stable` core |
| **Combined CI (this repo)** | here | all five plugins booting together vs `latest` core |
| Claude fix-bot | every repo's `claude-fix.yml` | reacts to a failed scheduled/main run: draft PR + report issue |

## Setup

The fix-bot needs, in this repo:

1. The Claude GitHub App installed (`claude /install-github-app`).
2. An `ANTHROPIC_API_KEY` repository secret.
