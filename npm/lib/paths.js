'use strict';

const fs = require('fs');
const path = require('path');

const PACKAGE_ROOT = path.resolve(__dirname, '..');

function detectRepoRoot(customRoot) {
  if (customRoot) {
    return path.resolve(customRoot);
  }
  return path.basename(PACKAGE_ROOT) === 'npm'
    ? path.resolve(PACKAGE_ROOT, '..')
    : PACKAGE_ROOT;
}

function resolvePaths(customRoot) {
  const repoRoot = detectRepoRoot(customRoot);
  return {
    packageRoot: PACKAGE_ROOT,
    repoRoot,
    backendAi: path.join(repoRoot, 'backend', 'ai'),
    hosting: path.join(repoRoot, 'repo_deck', 'hosting'),
    frontend: path.join(repoRoot, 'frontend'),
    tests: path.join(repoRoot, 'tests'),
    desktopEntry: path.join(repoRoot, 'main.py'),
    requirements: path.join(repoRoot, 'requirements.txt'),
    requirementsDev: path.join(repoRoot, 'requirements-dev.txt'),
  };
}

function checkPresence(resolvedPaths) {
  const target = resolvedPaths || resolvePaths();
  return {
    backendAi: fs.existsSync(target.backendAi),
    hosting: fs.existsSync(target.hosting),
    frontend: fs.existsSync(target.frontend),
    tests: fs.existsSync(target.tests),
    desktopEntry: fs.existsSync(target.desktopEntry),
    requirements: fs.existsSync(target.requirements),
    requirementsDev: fs.existsSync(target.requirementsDev),
  };
}

module.exports = {
  PACKAGE_ROOT,
  detectRepoRoot,
  resolvePaths,
  checkPresence,
};
