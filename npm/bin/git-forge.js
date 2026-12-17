#!/usr/bin/env node
'use strict';

const gitForge = require('../index.js');

const args = process.argv.slice(2);
const hasFlag = (...flags) => flags.some((flag) => args.includes(flag));

function printHelp() {
  console.log(`${gitForge.name} v${gitForge.version}

Usage:
  git-forge [options]

Options:
  --info          Show project metadata, structure, and resolved paths
  --json          Output --info as formatted JSON
  --start         Show exact commands to run the Python backend and Vite frontend
  --check-config  Validate effective runtime configuration from environment variables
  --version       Print package version
  --help          Show this help message

Repository: ${gitForge.repository}
Owner:      ${gitForge.organization} (${gitForge.author})`);
}

function printInfo(asJson) {
  const info = gitForge.getInfo();
  if (asJson) {
    console.log(JSON.stringify(info, null, 2));
    return;
  }

  console.log(`${info.name} v${info.version}`);
  console.log(info.description);
  console.log('');
  console.log(`Owner:      ${info.organization} (${info.author})`);
  console.log(`Repository: ${info.repository}`);
  console.log(`Node:       ${info.nodeEngine}`);
  console.log(`Repo Root:  ${info.paths.repoRoot}`);
  console.log('');
  console.log('Repository structure:');
  Object.entries(info.structure).forEach(([dir, role]) => {
    console.log(`  - ${dir}: ${role}`);
  });
  console.log('');
  console.log('Resolved paths:');
  console.log(`  - backend/ai:        ${info.paths.backendAi} (${info.present.backendAi ? 'present' : 'not found'})`);
  console.log(`  - repo_deck/hosting: ${info.paths.hosting} (${info.present.hosting ? 'present' : 'not found'})`);
  console.log(`  - frontend:          ${info.paths.frontend} (${info.present.frontend ? 'present' : 'not found'})`);
  console.log(`  - tests:             ${info.paths.tests} (${info.present.tests ? 'present' : 'not found'})`);
  console.log('');
  console.log('Run `git-forge --start` for backend, Ollama, and frontend startup commands.');
}

function printConfigCheck() {
  const loaded = gitForge.lib.config.loadConfig(process.env);
  const validation = gitForge.lib.config.validateConfig(loaded);

  console.log('Effective configuration:');
  console.log(JSON.stringify(loaded, null, 2));

  if (!validation.valid) {
    console.error('\nConfiguration errors:');
    validation.errors.forEach((err) => console.error(`  - ${err}`));
    process.exitCode = 1;
    return;
  }

  console.log('\nConfiguration is valid.');
}

if (hasFlag('--version', '-v')) {
  console.log(gitForge.version);
} else if (hasFlag('--help', '-h')) {
  printHelp();
} else if (hasFlag('--start')) {
  gitForge.start();
} else if (hasFlag('--check-config')) {
  printConfigCheck();
} else if (hasFlag('--info', '--json')) {
  printInfo(hasFlag('--json'));
} else {
  printInfo(false);
  console.log('');
  console.log('Quick start commands:');
  console.log(`  Backend:  ${gitForge.commands.startBackend}`);
  console.log(`  Frontend: ${gitForge.commands.startFrontend}`);
  console.log(`  Tests:    ${gitForge.commands.runTests}`);
}
