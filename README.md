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
| Per-plugin CI | each `discourse-npn-*` repo | that plugin alone vs `latest` core (weekly + on PRs) |
| **Combined CI (this repo)** | here | all five plugins booting together vs `latest` core |
| Claude fix-bot | each plugin repo's `claude-fix.yml` (not this repo) | reacts to a failed scheduled/main run: draft PR + report issue |

## Update check

[`update-check.yml`](.github/workflows/update-check.yml) tells the forum's updater whether a
Discourse commit is safe to install. It picks the newest commit on `latest`, then:

- runs the server, front-end and browser tests of every plugin in [`plugins.txt`](plugins.txt)
  against that commit
- runs [`scripts/core_scan.py`](scripts/core_scan.py) over those plugins and the theme components in
  [`theme-components.txt`](theme-components.txt), looking for imports, site settings, gems and
  `modifyClass` targets the commit no longer has. Only things missing since the last passing
  commit fail the check.

The answer is written to `status.json` on the `update-status` branch: `last` is the latest run and
`passed` is the last commit where everything passed. It runs every Tuesday, ahead of the forum's
Wednesday update, and from the Actions tab at any time.

When you install a plugin or a theme component on the forum, add it to the list here.

## Setup

The fix-bot needs, in this repo:

1. The Claude GitHub App installed (`claude /install-github-app`).
2. An `ANTHROPIC_API_KEY` repository secret.

The workflow's `permissions` block must include `id-token: write` (claude-code-action
authenticates via OIDC) and `actions: read` (the bot reads the failed run with
`gh run view`). Declaring any permissions drops the rest to none, so both have to be
listed explicitly. Without them the bot fails on its first real trigger with
"Could not fetch an OIDC token".

## Incident log

- **2026-10-26: weekly run red in six plugin repos; this repo stayed green.**
  Three unrelated causes landed the same week:
  - **Core vips socket path (5 repos).** Core turned on libvips image processing by default
    ([discourse/discourse#44870](https://github.com/discourse/discourse/pull/44870)). The private
    vips worker bound its Unix socket under `Rails.root/tmp`, and the reusable plugin workflow
    checks core out at `/__w/<repo>/<repo>`. That put the repo name in the path twice, so any
    repo name longer than about 25 characters went over Linux's 108-byte socket limit, and
    `db:migrate` crashed with "too long unix socket path". This repo and `discourse-npn-locations`
    have short enough names that they passed. Production (`/var/www/discourse`) was never
    affected. Fixed upstream in
    [discourse/discourse#45118](https://github.com/discourse/discourse/pull/45118). **Watch for
    this class of bug when naming new plugin repos**: anything core derives from `Rails.root`
    gets longer in plugin CI.
  - **Ruby 4.0 CI image (locations).** `benchmark` is no longer a default gem, and the old
    rubocop 1.50.2 in the lockfile required it. Bumped rubocop-discourse/rubocop
    ([discourse-npn-locations#2](https://github.com/davidkingham/discourse-npn-locations/pull/2)).
  - **New core i18n lint rules (critique-engagement).** Plural keys may only have `one`/`other`,
    and the phrase "private message" is banned
    ([discourse-npn-critique-engagement#4](https://github.com/davidkingham/discourse-npn-critique-engagement/pull/4)).

  The fix-bot also failed in every repo: it had never triggered before and was missing the
  permissions above. That is now fixed in all six plugin repos.

