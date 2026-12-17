'use strict';

const gitForge = require('../index.js');

const instructions = gitForge.getStartInstructions({
  platform: process.platform,
  config: {
    serverUrl: 'http://127.0.0.1:8000',
    aiBaseUrl: 'http://localhost:11434/v1',
    aiModel: 'qwen2.5-coder:7b',
    pythonBin: 'python3',
  },
});

console.log(instructions);
