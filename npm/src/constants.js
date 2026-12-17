'use strict';

const ORGANIZATION = 'Palmy Flask Business';

const STRUCTURE = Object.freeze({
  'backend/ai': 'AI router, provider, patches, and workspaces',
  'repo_deck/hosting': 'Hosting server, auth, database, git_http, and repositories',
  frontend: 'DeckPilot Vite frontend application',
  tests: 'Automated Python test suite (3 test files)',
});

const DEFAULTS = Object.freeze({
  serverUrl: 'http://127.0.0.1:8000',
  aiBaseUrl: 'http://localhost:11434/v1',
  aiModel: 'qwen2.5-coder:7b',
  pythonBin: 'python',
});

const ENV_VARS = Object.freeze({
  SERVER_URL: 'GIT_FORGE_SERVER_URL',
  AI_BASE_URL: 'GIT_FORGE_AI_BASE_URL',
  AI_MODEL: 'GIT_FORGE_AI_MODEL',
  PYTHON_BIN: 'GIT_FORGE_PYTHON_BIN',
});

module.exports = {
  ORGANIZATION,
  STRUCTURE,
  DEFAULTS,
  ENV_VARS,
};
