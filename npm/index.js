'use strict';

const pkg = require('./package.json');
const paths = require('./lib/paths');
const commands = require('./lib/commands');
const config = require('./lib/config');
const constants = require('./src/constants');
const metadata = require('./src/metadata');
const runner = require('./src/runner');

module.exports = {
  name: pkg.name,
  version: pkg.version,
  description: pkg.description,
  author: pkg.author,
  organization: constants.ORGANIZATION,
  repository: pkg.repository.url,
  homepage: pkg.homepage,
  structure: constants.STRUCTURE,
  defaults: constants.DEFAULTS,
  envVars: constants.ENV_VARS,
  paths: paths.resolvePaths(),
  commands: commands.buildCommands(),
  getInfo: metadata.getInfo,
  getStartInstructions: runner.getStartInstructions,
  start: runner.start,
  lib: {
    paths,
    commands,
    config,
  },
  src: {
    constants,
    metadata,
    runner,
  },
};
