'use strict';

const pkg = require('../package.json');
const { resolvePaths, checkPresence } = require('../lib/paths');
const { buildCommands } = require('../lib/commands');
const { loadConfig } = require('../lib/config');
const { ORGANIZATION, STRUCTURE, DEFAULTS } = require('./constants');

function getInfo(options = {}) {
  const paths = resolvePaths(options.repoRoot);
  const present = checkPresence(paths);
  const config = loadConfig(options.env, options.config);
  const commands = buildCommands({
    pythonBin: config.pythonBin,
    aiModel: config.aiModel,
  });

  return {
    name: pkg.name,
    version: pkg.version,
    description: pkg.description,
    author: pkg.author,
    organization: ORGANIZATION,
    repository: pkg.repository.url,
    repositoryDirectory: pkg.repository.directory,
    homepage: pkg.homepage,
    nodeEngine: pkg.engines.node,
    paths,
    present,
    structure: STRUCTURE,
    defaults: DEFAULTS,
    config,
    commands,
  };
}

module.exports = {
  getInfo,
};
