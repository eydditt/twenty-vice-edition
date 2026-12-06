
# TWENTY architecture

## Source development

```mermaid
flowchart LR
    B[Browser] -->|page and relative /api| N[Nuxt on 127.0.0.1:3000]
    N -->|allowlisted route relay| F[FastAPI on 127.0.0.1:8401]
    F --> D[(PostgreSQL or local SQLite)]
    F --> G[LangGraph]
    G -->|LangChain ChatOpenAI| O[OpenAI]
    F -. optional .-> M[SMTP]
```

## Installed player copy

```mermaid
flowchart LR
    L[Native launcher] -->|starts owned loopback server| F[FastAPI on a local port]
    L -->|opens default browser| B[Browser]
    B -->|static Nuxt files and /api| F
    F --> S[Per-user settings and preferences]
    F --> D[(Embedded SQLite)]
    F --> G[LangGraph]
    G -->|LangChain ChatOpenAI| O[OpenAI]
    F -. optional .-> M[SMTP]
```

The installed launcher runs one application, using routers directly under `/api`. That router table replaces the Nuxt proxy allow-list. Static files are served by FastAPI and deep links use the SPA shell. Unknown API paths return API errors. The launcher owns the listening socket, prefers port 8401, and binds only to 127.0.0.1. Closing it stops the server.

## One question

| Step | File | Action |
|---|---|---|
| 1 | `frontend/app/components/MissionHud.vue` | Ask submits the current text and keeps one submission ID for retries. |
| 2 | `frontend/app/composables/useSession.ts`, `useApi.ts` | POST `/api/games/{id}/ask` with `{text, submission_id}`, the session cookie and CSRF header. |
| 3 | `frontend/server/api/[...path].ts`, `frontend/server/utils/proxy-policy.ts` | In source mode, the proxy verifies the method and path and relays the request. In installed mode, FastAPI handles the same path directly. |
| 4 | `backend/routers/games.py`, `backend/auth_dependencies.py` | Browser origin, JSON content type, session and CSRF checks run. |
| 5 | `backend/services/gameplay.py` | The game is checked for ownership. PostgreSQL uses transactions and row locks. SQLite reserves a turn and releases its writer lock during model work. A repeated submission ID can replay its stored result. |
| 6 | `twenty/rules.py`, `twenty/graph.py` | Rules check the move. LangGraph routes to question, guess or hint, advances the move count and reveals the secret only after a terminal result. |
| 7 | `twenty/llm.py`, `meter.py` | AI mode calls LangChain ChatOpenAI with a fixed host prompt, validates the JSON shape and retries parsing once. A failed question becomes unclear. Practice uses local catalog facts and matching. |
| 8 | `backend/services/gameplay.py`, `backend/services/campaign.py` | The authoritative state and idempotent response commit together. A campaign win unlocks the next district. A Level 10 win records Vice Legend. |
| 9 | `frontend/app/components/MissionHud.vue`, `WorldScene.vue`, `FinalScene.vue` | The public result updates history, moves and available actions. The UI shows the outcome and changes districts after the server confirms progress. |

## Browser API

| Method and path | Purpose |
|---|---|
| GET `/api/health`, `/api/health/db` | Liveness and database readiness |
| POST `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | Account and session lifecycle |
| GET `/api/auth/me` | Restore player session and CSRF token |
| POST `/api/auth/forgot-password`, `/api/auth/reset-password` | Request and consume password-recovery links |
| GET `/api/profile/stats`, PATCH `/api/profile/username`, POST `/api/profile/change-password` | Profile and credentials |
| GET `/api/campaign`, POST `/api/campaign/mission` | Campaign progress, mission creation and resume |
| POST `/api/games` | Create Quick Play game |
| GET `/api/games/latest`, `/api/games/history`, `/api/games/{id}` | Resume or inspect the player's games |
| POST `/api/games/{id}/ask`, `/guess`, `/hint` | Submit a move |
| GET `/api/leaderboard` | Ranked results |
| GET `/api/setup/status` | Installed readiness, email availability and preferences |
| POST `/api/setup/details`, `/test-key`, `/test-email`, `/save` | Authorized installed setup |
| POST `/api/preferences` | Store validated display and sound preferences in installed mode |

## Privacy and recovery

First-run setup can save local preferences without credentials, and account and Practice Mode requests use only the local backend and built-in catalog. AI Host is configured separately. If OpenAI rejects a request, the installed API reports that AI Host is unavailable and preserves the current move count.

The optional API key and SMTP password go from the setup form to the loopback backend. Responses indicate only whether a key is saved. A fresh launcher token and exact Host and Origin checks protect setup writes. Credentials are saved atomically to an owner-only per-user settings file. Environment variables have precedence. Installed mode skips the developer dotenv files. Developer credentials stay in private files or environment variables. The launcher pins live calls to the official OpenAI API.

Password hashes use Argon2. Session cookies are HttpOnly and authenticated writes require a CSRF header. Game IDs are immutable, user identity is casefolded for uniqueness, and the secret stays server-side during play. SMTP is optional. With SMTP off, forgot-password issues no reset token. With SMTP configured, a link points at the running origin and expires in 30 minutes. Its token is single-use and successful reset revokes old sessions.
