'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const paths = require('../lib/paths');
const commands = require('../lib/commands');
const config = require('../lib/config');

test('paths.resolvePaths detects repo root as parent of npm/', () => {
  const resolved = paths.resolvePaths();
  assert.equal(path.basename(resolved.packageRoot), 'npm');
  assert.equal(resolved.repoRoot, path.resolve(resolved.packageRoot, '..'));
  assert.ok(resolved.backendAi.endsWith(path.join('backend', 'ai')));
  assert.ok(resolved.hosting.endsWith(path.join('repo_deck', 'hosting')));
  assert.ok(resolved.frontend.endsWith('frontend'));
  assert.ok(resolved.tests.endsWith('tests'));
});

test('paths.resolvePaths honors customRoot override', () => {
  const custom = '/tmp/example-git-forge';
  const resolved = paths.resolvePaths(custom);
  assert.equal(resolved.repoRoot, path.resolve(custom));
  assert.equal(resolved.frontend, path.join(path.resolve(custom), 'frontend'));
});

test('commands.buildCommands and getActivationCommand respect options and platform', () => {
  const built = commands.buildCommands({ pythonBin: 'python3', aiModel: 'llama3:8b', venvDir: '.env' });
  assert.equal(built.startBackend, 'python3 -m repo_deck.hosting.server');
  assert.equal(built.pullOllamaModel, 'ollama pull llama3:8b');
  assert.equal(built.startFrontend, 'cd frontend && npm install && npm run dev');
  assert.equal(commands.getActivationCommand('linux', '.venv'), 'source .venv/bin/activate');
  assert.equal(commands.getActivationCommand('win32', '.venv'), '.venv\\Scripts\\Activate.ps1');
});

test('config.loadConfig and validateConfig validate URLs and required strings', () => {
  const loaded = config.loadConfig({
    GIT_FORGE_SERVER_URL: 'http://localhost:9000',
    GIT_FORGE_AI_BASE_URL: 'https://api.example.com/v1',
    GIT_FORGE_AI_MODEL: 'custom-model',
    GIT_FORGE_PYTHON_BIN: 'python3',
  });
  assert.deepEqual(config.validateConfig(loaded), { valid: true, errors: [] });

  const invalid = config.validateConfig({
    serverUrl: 'not-a-url',
    aiBaseUrl: 'ftp://example.com',
    aiModel: '',
    pythonBin: '   ',
  });
  assert.equal(invalid.valid, false);
  assert.equal(invalid.errors.length, 4);
});
