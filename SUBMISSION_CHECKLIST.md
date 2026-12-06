# Assignment submission checklist

Repository: https://github.com/eydditt/twenty-vice-edition

This document maps the assignment requirements to the implementation. It does not claim a check has passed unless there is a corresponding test or completed GitHub Actions run.

## Required features

| Assignment requirement | Implementation |
|---|---|
| Create a Nuxt 4 frontend and connect it to the game backend | Nuxt 4 is declared in `frontend/package.json`. The player UI is in `frontend/app/`; `frontend/server/api/[...path].ts` forwards the allow-listed same-origin `/api` requests to FastAPI in `backend/main.py`. |
| Login page with account creation, password reset, and forgot password | Pages: `frontend/app/pages/login.vue`, `register.vue`, `forgot-password.vue`, and `reset-password.vue`. API routes: `backend/routers/auth.py`. Passwords use Argon2 hashes; reset tokens are single-use and expire. Email delivery is configurable and optional. |
| Give each player a unique, non-duplicated in-game ID | `backend/models.py` defines the player UUID as the user table's primary key. PostgreSQL and SQLite migrations protect the ID from being changed. `frontend/app/pages/profile.vue` displays and lets the player copy the ID. |
| Save player game state in a database | `backend/models.py` stores game state and move count; `backend/services/gameplay.py` persists moves and idempotent submissions. Campaign runs and missions are persisted too. Source mode supports PostgreSQL; the installed build uses per-user SQLite. |
| Create a leaderboard screen | `frontend/app/pages/leaderboard.vue` displays rankings. `backend/routers/leaderboard.py` and `backend/services/statistics.py` calculate wins, losses, win rate, and move statistics. |
| Allow username and password changes | `frontend/app/pages/profile.vue` provides the profile forms. `backend/routers/profile.py` validates username updates and verifies the current password before changing it. |

## Optional effects and additional work

The game includes a ten-district campaign, a 3D Three.js world with a Canvas fallback, movement and character animations, sound and ambience, fullscreen and pause controls, and victory/defeat result effects.

## Verification and release

The GitHub Actions workflow `.github/workflows/release.yml` is configured to run:

- Backend tests using a dedicated PostgreSQL role and test database.
- Frontend unit tests and Nuxt type checking.
- Browser end-to-end tests against an isolated SQLite fixture, including keyless first run and AI Host error handling in installed mode.
- Windows and Linux installer builds, release-file checks, and installer smoke tests.
- Secret and tracked-file checks using `installer/verify_release.py`.

The [GitHub Actions page](https://github.com/eydditt/twenty-vice-edition/actions) shows checks for the tagged commit. The [v1.0.3 release](https://github.com/eydditt/twenty-vice-edition/releases/tag/v1.0.3) contains installers and SHA-256 checksums for both platforms after the workflow passes.

## First-run setup and the original guide

| Check | Status |
|---|---|
| Install and play without a key | Verified on a fresh Ubuntu 22.04 container without network access and in an isolated Windows bundle profile. Keyless setup supports local registration and sign-in, questions and hints, wins and losses, and saved-game recovery after restart. |
| AI Host without credits | A mocked provider refusal verified that the player gets a clear error and keeps the move. The player can continue in Practice Mode. |
| First-run key requirement in sections 3 and 3.3 | The guide requires a validated key before login. v1.0.3 allows players to skip that step for Practice Mode. A valid key and available credits are still required for AI Host. The saved-key indicator uses a fixed mask. The guide specifies showing the final four characters. Both differences need lecturer acceptance for strict compliance. |
| Clean-machine live-key playthroughs in section 7 | Pending on Windows and Ubuntu. The available OpenAI API credits are exhausted. |

[Original submission guide](submission.md)

## Benchmark status

The required 20-game AI benchmark is pending because the available OpenAI API credits are exhausted. The measured average cost, p95 latency, and projections based on actual usage are pending. [Budget estimate](submission/estimate.md)

The manual **Paid 20-game benchmark** workflow requires a funded `OPENAI_API_KEY` Actions secret and explicit approval of up to US$0.27 in estimated API usage. A completed run publishes the measured Markdown and CSV reports and updates the README.

## Submit

Submit the public repository URL:

https://github.com/eydditt/twenty-vice-edition

The repository is public, so the instructor does not need a collaborator invitation. If the assignment portal also accepts a release link, use:

https://github.com/eydditt/twenty-vice-edition/releases/tag/v1.0.3
