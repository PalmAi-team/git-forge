# `@palmy-flask/git-forge`

Node.js package and CLI wrapper for **REPO-DECK** / **DeckPilot** ([`PalmAi-team/git-forge`](https://github.com/PalmAi-team/git-forge)), located inside the `npm/` directory so the Python backend, Vite frontend, desktop manager, and Python tests stay intact at the repository root.

## Install

```bash
npm install @palmy-flask/git-forge
```

Requires **Node.js >= 18**.

## CLI Usage

```bash
npx git-forge --info
npx git-forge --info --json
npx git-forge --start
npx git-forge --check-config
npx git-forge --version
npx git-forge --help
```

Or when installed globally (`npm install -g @palmy-flask/git-forge`):

```bash
git-forge --start
```

## Programmatic Usage

```js
const gitForge = require('@palmy-flask/git-forge');

const info = gitForge.getInfo();
console.log(info.name, info.version, info.paths);

const validation = gitForge.lib.config.validateConfig(info.config);
console.log('Config valid:', validation.valid);

console.log(gitForge.getStartInstructions());
```

## Run the Python Backend & AI

From the repository root (`..`):

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m repo_deck.hosting.server
```

Open `http://127.0.0.1:8000` to register and create repositories. The default AI provider expects Ollama at `http://localhost:11434/v1` with `qwen2.5-coder:7b`:

```bash
ollama pull qwen2.5-coder:7b
```

## Run the Vite Frontend

```bash
cd frontend
npm install
npm run dev
```

## Development & Verification

Inside `npm/`:

```bash
npm test
npm pack --dry-run
node examples/inspect-project.js
node examples/start-guide.js
```

Run the Python tests from the repository root:

```bash
python -m pip install -r requirements-dev.txt && python -m unittest discover -s tests -v
```

## Documentation

- [Architecture](docs/architecture.md)
- [CLI Reference](docs/cli.md)
- [Programmatic API](docs/api.md)

## Owner & Contact

- **Package:** `@palmy-flask/git-forge`
- **Owner:** Jayden Imel, Palmy Flask Business
- **Contact:** `palmyflask@outlook.com`
- **Repository:** https://github.com/PalmAi-team/git-forge (`npm/`)
