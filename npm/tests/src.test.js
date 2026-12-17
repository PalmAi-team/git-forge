'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');

const constants = require('../src/constants');
const metadata = require('../src/metadata');
const runner = require('../src/runner');

test('constants exposes expected repository structure and defaults', () => {
  assert.equal(constants.ORGANIZATION, 'Palmy Flask Business');
  assert.ok(constants.STRUCTURE['backend/ai']);
  assert.ok(constants.STRUCTURE['repo_deck/hosting']);
  assert.ok(constants.STRUCTURE.frontend);
  assert.ok(constants.STRUCTURE.tests);
  assert.equal(constants.DEFAULTS.serverUrl, 'http://127.0.0.1:8000');
  assert.equal(constants.DEFAULTS.aiBaseUrl, 'http://localhost:11434/v1');
  assert.equal(constants.DEFAULTS.aiModel, 'qwen2.5-coder:7b');
});

test('metadata.getInfo returns complete package and repository info', () => {
  const info = metadata.getInfo();
  assert.equal(info.name, '@palmy-flask/git-forge');
  assert.equal(info.version, '1.0.0');
  assert.equal(info.repositoryDirectory, 'npm');
  assert.equal(typeof info.present.backendAi, 'boolean');
  assert.equal(typeof info.present.hosting, 'boolean');
  assert.equal(info.config.serverUrl, constants.DEFAULTS.serverUrl);
});

test('runner.start logs instructions by default and guards missing backend on run=true', () => {
  const logs = [];
  const errors = [];
  const logger = {
    log: (msg) => logs.push(msg),
    error: (msg) => errors.push(msg),
  };

  const dryRun = runner.start({ run: false, logger });
  assert.equal(dryRun.started, false);
  assert.ok(logs[0].includes('python -m repo_deck.hosting.server'));
  assert.ok(logs[0].includes('cd frontend && npm install && npm run dev'));

  const missingBackend = runner.start({
    run: true,
    repoRoot: '/tmp/nonexistent-git-forge-repo-xyz',
    logger,
  });
  assert.equal(missingBackend.started, false);
  assert.ok(errors[0].includes('repo_deck/hosting/'));
});
