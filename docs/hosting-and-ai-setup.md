# REPO-DECK hosting and DeckPilot setup

DeckPilot is an OpenAI-compatible streaming client. It sends repository context only when an authenticated repository owner calls the AI API. Configure a local Ollama model for local inference or point `AI_BASE_URL` and `AI_API_KEY` at another compatible provider. When using an external provider, repository code and diffs are sent to that provider.

The backend stores bare repositories and per-repository AI workspaces under `REPOS_ROOT_DIR`. Account data is stored in SQLite under `REPO_DECK_DATA_DIR`. Keep both paths on persistent storage and back them up together.

## 1. Run locally with Ollama

Install Git, Python 3.10+, Node.js 20.19+ (for the Vite UI), and [Ollama](https://ollama.com/). If Ollama is not already running as a service, start it in a terminal:

```bash
ollama serve
```

In another terminal, download the default code model:

```bash
ollama pull qwen2.5-coder:7b
```

In another terminal, from the repository root, create and activate a Python environment, then install the backend dependencies:

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Configure and start the API. Ollama's OpenAI-compatible API is at `http://localhost:11434/v1`:

```bash
export HOST=127.0.0.1
export PORT=8000
export REPO_DECK_DATA_DIR="$PWD/data"
export REPOS_ROOT_DIR="$PWD/data/repos"
export CORS_ORIGIN="http://localhost:5173"
export AI_BASE_URL="http://localhost:11434/v1"
export AI_API_KEY="ollama"
export AI_MODEL="qwen2.5-coder:7b"
python -m repo_deck.hosting.server
```

For Windows PowerShell, set the same values with `$env:NAME="value"` before running the Python command. The API listens on `http://127.0.0.1:8000`; repository and SQLite data persist under `data/`.

Run the separate static assistant UI in a second terminal:

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://127.0.0.1:5173`). Register an account at the backend's repository UI (`http://127.0.0.1:8000`), then sign in to DeckPilot with the same account. Create or select one of your repositories and submit an AI request.

## 2. Docker Compose with persistent storage

Docker Compose stores the SQLite database and Git repositories in the named `repo_deck_data` volume, mounted at `/data`. The Ollama model cache has a separate persistent `ollama_data` volume.

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
curl --fail http://localhost:8000/api/health
curl --fail http://localhost:8000/api/ai/health
```

The web UI is at `http://localhost:8080`; the API is at `http://localhost:8000`. The default Compose configuration points at the optional Ollama service; without its profile, `/api/ai/health` reports the provider offline until you select a reachable provider in `.env`.

To run Ollama in Compose and preserve its downloaded models:

```bash
docker compose --profile local-ai up --build -d
docker compose exec ollama ollama pull qwen2.5-coder:7b
curl --fail http://localhost:8000/api/ai/health
```

For host-installed Ollama on Linux, set this in `.env` instead:

```dotenv
AI_BASE_URL=http://host.docker.internal:11434/v1
AI_API_KEY=ollama
AI_MODEL=qwen2.5-coder:7b
```

`host.docker.internal` is mapped to the host gateway by Compose. For OpenRouter, Gemini, OpenAI, or vLLM, set `AI_BASE_URL` to that provider's OpenAI-compatible `/v1` URL, set its secret `AI_API_KEY` in the deployment environment (not in Git), and select a supported `AI_MODEL`.

### Deploy on Render, Railway, Fly.io, or a Linux VPS

Use the repository root as the Docker build context and `backend/Dockerfile` as the Dockerfile. Configure the service to listen on `0.0.0.0` and the platform-provided `PORT`. Set `REPO_DECK_DATA_DIR=/data` and `REPOS_ROOT_DIR=/data/repos`, then attach a persistent disk/volume mounted at `/data`. Set `CORS_ORIGIN` to the exact static frontend origin and set `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` in the platform's environment/secrets manager.

- **Render:** create a Docker web service with the repository root as context and `backend/Dockerfile`; add a persistent disk mounted at `/data`, and add the environment values above.
- **Railway:** deploy from the repository with `backend/Dockerfile`; attach a volume mounted at `/data`, then add the environment variables in the service settings.
- **Fly.io:** build with the repository root context and `backend/Dockerfile`; create and mount a volume at `/data` in `fly.toml`, then set secrets with `fly secrets set AI_API_KEY=...` and configure the other environment values. Ensure the service's internal port is `8000`.
- **Linux VPS/Dokploy:** install Docker Engine and Compose, then clone and configure the service:

  ```bash
  git clone https://github.com/PalmAi-team/git-forge.git repo-deck
  cd repo-deck
  cp .env.example .env
  ```

  Edit `.env` to set `CORS_ORIGIN` and your AI provider settings, then start the services:

  ```bash
  docker compose up --build -d
  docker compose ps
  docker compose logs --tail=100 backend
  curl --fail http://localhost:8000/api/health
  ```

  The named volumes survive container recreation; use `docker compose down` (not `down -v`) for routine maintenance. Keep one backend instance attached to a given `/data` volume; the SQLite database and workspace coordination are intended for a single instance.

The Docker image runs as an unprivileged user. For a host bind mount instead of the named volume, make its `/data` directory writable by UID/GID `10001`. Do not expose the development API directly to the public internet: terminate HTTPS at a trusted reverse proxy, restrict CORS to your actual frontend origins, set rate limits at the proxy, and back up `/data`. The default Git request body limit is 128 MiB; change `REPO_DECK_MAX_GIT_REQUEST_BYTES` for larger pushes.

## 3. Deploy the static DeckPilot frontend

The Vite frontend is in `frontend/`; it contains no provider API key. `VITE_API_URL` is a public build-time backend URL, not a secret. The backend must allow the deployed website's exact origin in `CORS_ORIGIN`.

### Cloudflare Pages

1. Create a Pages project connected to this repository.
2. Set the root directory to `frontend`, build command to `npm ci && npm run build`, and output directory to `dist`.
3. Add `VITE_API_URL=https://your-api.example.com` as a production build environment variable.
4. On the backend, set `CORS_ORIGIN=https://your-project.pages.dev` (or your custom domain) and redeploy.

### GitHub Pages

The included `.github/workflows/deploy-frontend.yml` builds and deploys `frontend/dist`.

1. In repository **Settings → Pages**, select **GitHub Actions** as the deployment source.
2. In **Settings → Secrets and variables → Actions → Variables**, add `VITE_API_URL` with the public HTTPS backend origin, without a trailing slash.
3. Push a change under `frontend/` or run the `Deploy DeckPilot frontend` workflow manually.
4. Set backend `CORS_ORIGIN` to the resulting `https://<owner>.github.io` or project Pages origin, then redeploy the backend.

GitHub Pages and Cloudflare Pages are public static hosts. Never put `AI_API_KEY`, account tokens, or other credentials in frontend environment variables or bundled assets.

## API behavior and patch safety

- `GET /api/ai/health` pings the configured provider's `/models` endpoint and reports connectivity and setup instructions.
- `POST /api/ai/chat` streams server-sent events. It supports `explain`, `fix`, `generate`, and `commit-msg`; request bodies include `owner`, `repository`, `mode`, and optional active-file selection, traceback, request text, or client `staged_diff`.
- `POST /api/ai/apply` accepts a raw unified diff or one fenced `diff` block and explicitly applies it only to the authenticated owner's persistent workspace. It rejects absolute/traversal paths, `.git` paths, symlink escapes, paths with whitespace or quoting, unsupported rename/copy patches, and patches rejected by `git apply --check`. It never commits or pushes changes.

The API creates an AI workspace from the hosted bare repository on first use. Clean workspaces are fast-forwarded from the bare repository; dirty workspaces are preserved and not overwritten. `commit-msg` uses the workspace's actual staged diff, or a client-supplied `staged_diff` (for example, output from `git diff --cached` in a desktop client). The AI endpoints require a bearer token and repository ownership.

## Quick live SSE test

Create an account at the backend first, then set `REPO_DECK_TOKEN` to the bearer token returned by `/api/auth/login` and use one of your repository names and an existing file:

```bash
curl --no-buffer --fail-with-body \
  -X POST "${VITE_API_URL:-http://localhost:8000}/api/ai/chat" \
  -H "Authorization: Bearer ${REPO_DECK_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "owner": "your-username",
    "repository": "your-repository",
    "mode": "explain",
    "active_file": "README.md",
    "selection_start": 1,
    "selection_end": 8,
    "instruction": "Explain this section."
  }'
```

Token chunks arrive as `data: {"token":"..."}` events and the stream ends with `data: [DONE]`. Provider failures after streaming begins are sent as an SSE `error` event.
