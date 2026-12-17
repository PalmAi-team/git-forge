'use strict';

const gitForge = require('../index.js');

const info = gitForge.getInfo();
const validation = gitForge.lib.config.validateConfig(info.config);

console.log(`${info.name} v${info.version}`);
console.log(`Repo Root: ${info.paths.repoRoot}`);
console.log('Config valid:', validation.valid);
console.log('Present components:', info.present);
