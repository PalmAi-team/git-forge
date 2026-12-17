# CLI Reference

The `git-forge` binary is located at `npm/bin/git-forge.js` and registered via the `bin` field in `package.json`.

## Usage

```bash
git-forge [options]
```

Or via `npx`:

```bash
npx git-forge --info
```

## Options

| Flag | Description |
| :--- | :--- |
| `--info` | Print package metadata, owner, repository structure, and resolved paths. |
| `--json` | Output the `--info` payload as formatted JSON. |
| `--start` | Print exact commands to start the Python backend, Ollama model, Vite frontend, and desktop app. |
| `--check-config` | Load environment variables, display effective config JSON, and exit non-zero on invalid values. |
| `--version`, `-v` | Print the package version (`1.0.0`). |
| `--help`, `-h` | Print CLI usage and options. |

## Environment Variables

- `GIT_FORGE_SERVER_URL` — Default: `http://127.0.0.1:8000`
- `GIT_FORGE_AI_BASE_URL` — Default: `http://localhost:11434/v1`
- `GIT_FORGE_AI_MODEL` — Default: `qwen2.5-coder:7b`
- `GIT_FORGE_PYTHON_BIN` — Default: `python`
