'use strict';

const { spawn } = require('child_process');
const { getInfo } = require('./metadata');
const { getActivationCommand } = require('../lib/commands');

function getStartInstructions(options = {}) {
  const info = getInfo(options);
  const activation = getActivationCommand(options.platform);

  return [
    `${info.name} v${info.version}`,
    info.description,
    '',
    '1. Python Hosting Backend & DeckPilot API:',
    `   ${info.commands.createVenv}`,
    `   ${activation}`,
    `   ${info.commands.installBackend}`,
    `   ${info.commands.startBackend}`,
    `   Open ${info.config.serverUrl} to register and create repositories.`,
    '',
    '2. Local AI Provider (Ollama default):',
    `   Endpoint: ${info.config.aiBaseUrl}`,
    `   ${info.commands.pullOllamaModel}`,
    '',
    '3. DeckPilot Vite Frontend:',
    `   ${info.commands.startFrontend}`,
    '',
    '4. Optional Desktop Manager (requires Git and Tk support):',
    `   ${info.commands.startDesktop}`,
    '',
    '5. Test Suites:',
    `   Node package tests: ${info.commands.runTests}`,
    `   Python tests:       ${info.commands.runPythonTests}`,
  ].join('\n');
}

function start(options = {}) {
  const { run = false, logger = console } = options;
  const info = getInfo(options);

  if (!run) {
    const instructions = getStartInstructions(options);
    logger.log(instructions);
    return { started: false, instructions, info };
  }

  if (!info.present.hosting) {
    const error =
      'Python hosting backend (repo_deck/hosting/) was not found at ' +
      `${info.paths.repoRoot}. Run inside a clone of ${info.repository} to launch the backend.`;
    logger.error(error);
    return { started: false, error, info };
  }

  const child = spawn(info.config.pythonBin, ['-m', 'repo_deck.hosting.server'], {
    cwd: info.paths.repoRoot,
    stdio: 'inherit',
  });

  return { started: true, process: child, info };
}

module.exports = {
  getStartInstructions,
  start,
};
