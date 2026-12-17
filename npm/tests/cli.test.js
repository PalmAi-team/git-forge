'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const gitForge = require('../index.js');

const CLI_PATH = path.resolve(__dirname, '..', 'bin', 'git-forge.js');

test('index.js connects lib/ and src/ modules cleanly', () => {
  assert.equal(gitForge.name, '@palmy-flask/git-forge');
  assert.equal(gitForge.version, '1.0.0');
  assert.equal(typeof gitForge.getInfo, 'function');
  assert.equal(typeof gitForge.getStartInstructions, 'function');
  assert.equal(typeof gitForge.start, 'function');
  assert.equal(typeof gitForge.lib.paths.resolvePaths, 'function');
  assert.equal(typeof gitForge.lib.commands.buildCommands, 'function');
  assert.equal(typeof gitForge.lib.config.validateConfig, 'function');
  assert.equal(typeof gitForge.src.metadata.getInfo, 'function');
  assert.equal(typeof gitForge.src.runner.start, 'function');
});

test('CLI supports --version, --help, --info, --json, --start, and --check-config', () => {
  const version = execFileSync(process.execPath, [CLI_PATH, '--version'], { encoding: 'utf8' }).trim();
  assert.equal(version, '1.0.0');

  const help = execFileSync(process.execPath, [CLI_PATH, '--help'], { encoding: 'utf8' });
  assert.ok(help.includes('--info'));
  assert.ok(help.includes('--start'));
  assert.ok(help.includes('--check-config'));

  const info = execFileSync(process.execPath, [CLI_PATH, '--info'], { encoding: 'utf8' });
  assert.ok(info.includes('@palmy-flask/git-forge v1.0.0'));
  assert.ok(info.includes('backend/ai'));

  const json = JSON.parse(execFileSync(process.execPath, [CLI_PATH, '--json'], { encoding: 'utf8' }));
  assert.equal(json.name, '@palmy-flask/git-forge');
  assert.equal(json.repositoryDirectory, 'npm');

  const startOut = execFileSync(process.execPath, [CLI_PATH, '--start'], { encoding: 'utf8' });
  assert.ok(startOut.includes('python -m repo_deck.hosting.server'));
  assert.ok(startOut.includes('npm run dev'));

  const checkOut = execFileSync(process.execPath, [CLI_PATH, '--check-config'], { encoding: 'utf8' });
  assert.ok(checkOut.includes('Configuration is valid.'));
});
