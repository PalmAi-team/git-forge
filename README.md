# REPO-DECK

REPO-DECK is a self-hosted Git repository manager with persistent bare Git repositories, a lightweight web UI, a local desktop manager, and **DeckPilot**, an OpenAI-compatible streaming coding assistant.

DeckPilot supports code explanation, bug diagnosis, code/test generation, Conventional Commit messages, bounded repository context, and explicit path-validated unified-diff application. Run it with Ollama or configure another compatible provider through environment variables.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m repo_deck.hosting.server
```

Open `http://127.0.0.1:8000` to register and create repositories. The default AI endpoint expects Ollama at `http://localhost:11434/v1` and model `qwen2.5-coder:7b`; start Ollama and run `ollama pull qwen2.5-coder:7b`. The DeckPilot Vite frontend runs separately from `frontend/`.

## Documentation

- [Hosting and DeckPilot setup](docs/hosting-and-ai-setup.md): local Ollama, Docker Compose volumes, deployment, static frontend publishing, API examples, and SSE verification.
- [Desktop repository manager](README.md#desktop-manager): local scanning, stage, commit, pull, and editor launch.

Run tests with `python -m pip install -r requirements-dev.txt && python -m unittest discover -s tests -v`.

## Desktop manager

The local desktop app remains available with `python main.py`. Install `requirements.txt` first; Git and Tk support are also required.
