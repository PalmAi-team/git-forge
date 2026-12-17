# Architecture

`@palmy-flask/git-forge` lives inside the `npm/` subdirectory of [`PalmAi-team/git-forge`](https://github.com/PalmAi-team/git-forge) so the existing Python backend, Vite frontend, and desktop manager remain untouched at the repository root.

## Repository Layout

- `backend/ai/` — AI router, provider, patches, and workspaces
- `repo_deck/hosting/` — Self-hosted Git server, auth, database, `git_http`, and repositories
- `frontend/` — DeckPilot Vite frontend application
- `tests/` — Automated Python test suite (3 test files)
- `main.py` — Optional local desktop manager (Tk + Git)
- `npm/` — Self-contained Node.js package and CLI wrapper

## Package Modules (`npm/`)

- `index.js` — Public entrypoint aggregating metadata, resolved paths, commands, and runtime helpers
- `bin/git-forge.js` — Executable CLI (`--help`, `--version`, `--info`, `--json`, `--start`, `--check-config`)
- `lib/paths.js` — Detects repository root (`..` when located inside `npm/`) and checks directory presence
- `lib/commands.js` — Generates setup, start, and test commands for Unix and Windows
- `lib/config.js` — Loads and validates environment-based configuration
- `src/constants.js` — Canonical metadata, default URLs/models, and environment variable names
- `src/metadata.js` — Composes structured project info from `package.json`, `lib/`, and `src/constants.js`
- `src/runner.js` — Formats startup instructions and optionally spawns the Python backend server
