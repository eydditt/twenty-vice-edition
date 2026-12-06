
# Developing TWENTY

The repository is public, so you can clone it directly with `git clone https://github.com/eydditt/twenty-vice-edition.git`. If its visibility is changed to private, the owner must invite you through **Settings → Collaborators** before you can clone it. Outside contributors can fork the repository and open a pull request. Use `git switch -c feature/<short-name>`, make small commits, and describe the checks you ran in the pull request.

## Source requirements

Use 64-bit Python 3.12 and Node.js 22 LTS (22.12+), with npm. Installed players receive the Python runtime and generated frontend. They do not need developer tools.

| Step | Windows PowerShell | Linux |
|---|---|---|
| Existing Conda workflow | `conda activate game` | `conda activate game` |
| Or create a virtual environment | `py -3.12 -m venv .venv` then `.\.venv\Scripts\Activate.ps1` | `python3.12 -m venv .venv` then `source .venv/bin/activate` |
| Install source dependencies | `python -m pip install -r requirements.txt -r requirements-dev.txt` | Same |
| Install frontend dependencies | `npm.cmd --prefix frontend ci` | `npm --prefix frontend ci` |
| Copy blank config templates for a new checkout | `Copy-Item .env.example .env` and `Copy-Item .env.example .env.backend` | `cp .env.example .env` and `cp .env.example .env.backend` |

Put `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env` for AI Host. Keep temporary SMTP settings, the frontend URL and DB settings in `.env.backend`. Shell environment variables override file values. Optional frontend variables can live in `frontend/.env` based on `frontend/.env.example`. URLs must match the origin used to open the browser.

### Database and migrations

**SQLite** is the simplest development route. Set `DB_ENGINE=sqlite` and `SQLITE_PATH` to a disposable absolute path in `.env.backend`. FastAPI applies `alembic-sqlite.ini` migrations at startup. Player releases always select the embedded database in the user data directory.

**PostgreSQL** development requires a dedicated `twenty_game` login with no superuser, role or database creation rights, and two databases owned by that role. After checking what already exists, an administrator can use these `psql` commands.

```sql
CREATE ROLE twenty_game LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
\password twenty_game
CREATE DATABASE twenty_questions OWNER twenty_game;
CREATE DATABASE twenty_questions_test OWNER twenty_game;
```

Use your own password in `.env.backend` and set the contact host, port, role and database names. For a deliberately selected development app database, review the target and back it up before `python -m alembic upgrade head`. Tests check and migrate the dedicated `twenty_questions_test` target. The existing main database on the original development machine still requires a separately approved backup and migration.

### Start and test

From the repo root, run `python -m backend.main` in terminal 1. In terminal 2 run `npm --prefix frontend run dev` (use `npm.cmd` on Windows PowerShell). Open [the development game](http://127.0.0.1:3000). The API uses port 8401. Windows can also use `start-local.cmd` after configuration.

- Backend offline and SQLite cases: `python -m pytest -q`.
- Include PostgreSQL: set `RUN_POSTGRES_TESTS=1` and leave `DB_ENGINE` unset or `postgresql`, then repeat pytest. Use the dedicated test database.
- Frontend: `npm --prefix frontend test` and `npm --prefix frontend run typecheck`.
- Developer browser tests: `npm --prefix frontend run build`, then run `npx playwright test` inside `frontend`. Set `VICE_GAME_PYTHON` to the Conda Python executable and `VICE_E2E_SQLITE=1` for the disposable SQLite fixture. Without the SQLite flag, browser tests target only the dedicated PostgreSQL test database. Install Chromium using `npx playwright install chromium` if Chrome is unavailable.
- Standalone browser test: `npm --prefix frontend run generate`, then run `npx playwright test --config playwright.installed.config.ts` inside `frontend`. The backend fixture uses bundled assets and mocks OpenAI and SMTP.
- Use `python -m pip check` to verify Python dependencies.

### Installer build

Install `installer/requirements.txt` in the active Python environment. Generate static files with `npm --prefix frontend run generate`. The native build scripts run this step unless asked to reuse generated files.

| Platform | Build and test |
|---|---|
| Windows x64 | Install Inno Setup 6. Run `powershell -NoProfile -ExecutionPolicy Bypass -File installer/build-windows.ps1 -Version 1.0.0`. Use `-Compiler <path to ISCC.exe>` if needed. Then use `installer/smoke-windows.ps1` on a machine without an existing TWENTY installation. |
| Ubuntu 22.04 x64 | Use native x64 Python 3.12, Tk/X11 build runtime libraries and `dpkg-deb`. Run `bash installer/build-linux.sh 1.0.0`. Test the resulting package using the application menu on a clean desktop VM. |

PyInstaller bundles the interpreter, Tcl/Tk and dependencies. Inno Setup creates the per-user Windows installer. `dpkg-deb` builds the Linux installer. Installers and SHA-256 checksums go in `dist/release/`. Build each package on its native operating system. Keep generated binaries out of Git. Release testing should cover first run, account creation, wins and losses, reopening, upgrade, and uninstall with and without retaining data.

## Source map

| Location | Purpose |
|---|---|
| `twenty/rules.py`, `twenty/graph.py` | Catalog, matching, hints and LangGraph decisions |
| `twenty/llm.py`, `meter.py`, `report.py` | OpenAI, response validation, metrics and benchmark |
| `backend/routers/`, `backend/services/` | API, persistence, ownership, accounts and campaign |
| `backend/installed.py`, `backend/local_settings.py` | Static serving, setup authorization and per-user preferences and settings |
| `installer/launcher.py`, `installer/` | Runtime, native packaging and artifact checks |
| `frontend/app/components/`, `frontend/app/utils/world/` | World renderer, Informant, mission UI and ten manifests |
| `frontend/server/` | Development-only proxy |
| `alembic/`, `alembic_sqlite/` | Engine-specific migrations |

## Benchmark and release

The benchmark is a real paid OpenAI API run, not a simulation. The script is deliberately budget-limited to 20 games, at most 400 requests, and US$0.27 estimated exposure before applicable taxes.

Preview the request and cost ceiling without making API calls:

```sh
python -m report --runs 20 --max-requests 400 --max-usd 0.27 --plan
```

To produce the required measured files, add an `OPENAI_API_KEY` repository Actions secret (Settings → Secrets and variables → Actions), then open **Actions → Paid 20-game benchmark → Run workflow** on the `main` branch and explicitly tick the `approve_paid` input. The workflow runs the same capped benchmark, uploads the raw output, and commits `submission/cost_report.md`, `submission/cost_report.csv`, and the measured `submission/estimate.md` only when all 20 games complete with known usage. Never put the API key in the repository, an issue, or a chat message. The key is read only from the GitHub Actions secret.

The `.github/workflows/release-ci.yml` workflow runs backend tests against PostgreSQL, frontend checks, browser end-to-end tests, and native packaging checks. It builds the Windows installer on Windows and the Linux `.deb` on Ubuntu 22.04, runs package smoke tests, and attaches both installers and SHA-256 checksums to a GitHub Release. The initial submission-release commit publishes `v1.0.0`; future releases are created by pushing a `vX.Y.Z` tag.

Never stage the raw workspace with `git add .`. Use `python installer/verify_release.py --source` and `--stage` for the explicit source allow-list, then `--git` to scan the staged blobs. Keep credential files, local settings, databases, test data, raw reports, build outputs, and archives private. The repository is public and can be submitted directly; no instructor invitation is needed while it remains public.
