'use strict';

const { DEFAULTS, ENV_VARS } = require('../src/constants');

function isValidHttpUrl(value) {
  try {
    const parsed = new URL(value);
    return parsed.protocol === 'http:' || parsed.protocol === 'https:';
  } catch {
    return false;
  }
}

function loadConfig(env = process.env, overrides = {}) {
  return {
    serverUrl: overrides.serverUrl || env[ENV_VARS.SERVER_URL] || DEFAULTS.serverUrl,
    aiBaseUrl: overrides.aiBaseUrl || env[ENV_VARS.AI_BASE_URL] || DEFAULTS.aiBaseUrl,
    aiModel: overrides.aiModel || env[ENV_VARS.AI_MODEL] || DEFAULTS.aiModel,
    pythonBin: overrides.pythonBin || env[ENV_VARS.PYTHON_BIN] || DEFAULTS.pythonBin,
  };
}

function validateConfig(config) {
  const errors = [];

  if (!config || typeof config !== 'object') {
    return { valid: false, errors: ['Config must be an object.'] };
  }

  if (!isValidHttpUrl(config.serverUrl)) {
    errors.push(`serverUrl must be a valid http(s) URL (got: ${config.serverUrl})`);
  }

  if (!isValidHttpUrl(config.aiBaseUrl)) {
    errors.push(`aiBaseUrl must be a valid http(s) URL (got: ${config.aiBaseUrl})`);
  }

  if (!config.aiModel || typeof config.aiModel !== 'string' || !config.aiModel.trim()) {
    errors.push('aiModel must be a non-empty string.');
  }

  if (!config.pythonBin || typeof config.pythonBin !== 'string' || !config.pythonBin.trim()) {
    errors.push('pythonBin must be a non-empty string.');
  }

  return {
    valid: errors.length === 0,
    errors,
  };
}

module.exports = {
  isValidHttpUrl,
  loadConfig,
  validateConfig,
};
