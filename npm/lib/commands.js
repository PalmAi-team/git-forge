'use strict';

const { DEFAULTS } = require('../src/constants');

function buildCommands(options = {}) {
  const pythonBin = options.pythonBin || DEFAULTS.pythonBin;
  const aiModel = options.aiModel || DEFAULTS.aiModel;
  const venvDir = options.venvDir || '.venv';

  return {
    createVenv: `${pythonBin} -m venv ${venvDir}`,
    activateVenvUnix: `source ${venvDir}/bin/activate`,
    activateVenvWindows: `${venvDir}\\Scripts\\Activate.ps1`,
    installBackend: `${pythonBin} -m pip install -r requirements.txt`,
    startBackend: `${pythonBin} -m repo_deck.hosting.server`,
    pullOllamaModel: `ollama pull ${aiModel}`,
    startFrontend: 'cd frontend && npm install && npm run dev',
    runPythonTests: `${pythonBin} -m pip install -r requirements-dev.txt && ${pythonBin} -m unittest discover -s tests -v`,
    runTests: 'npm test',
    startDesktop: `${pythonBin} main.py`,
  };
}

function getActivationCommand(platform = process.platform, venvDir = '.venv') {
  return platform === 'win32'
    ? `${venvDir}\\Scripts\\Activate.ps1`
    : `source ${venvDir}/bin/activate`;
}

module.exports = {
  buildCommands,
  getActivationCommand,
};
