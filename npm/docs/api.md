# Programmatic API Reference

```js
const gitForge = require('@palmy-flask/git-forge');
```

## Top-Level Exports (`index.js`)

- `name`, `version`, `description`, `author`, `organization`, `repository`, `homepage`
- `structure` — Frozen map of repository directories (`backend/ai`, `repo_deck/hosting`, `frontend`, `tests`)
- `defaults` — Default `serverUrl`, `aiBaseUrl`, `aiModel`, and `pythonBin`
- `envVars` — Environment variable names used by `lib/config.js`
- `paths` — Resolved paths from `lib/paths.resolvePaths()`
- `commands` — Command strings from `lib/commands.buildCommands()`
- `getInfo(options)` — Returns complete metadata including live filesystem presence checks and validated config
- `getStartInstructions(options)` — Returns formatted startup instructions string
- `start(options)` — Logs startup instructions by default; spawns `python -m repo_deck.hosting.server` when `{ run: true }` and `repo_deck/hosting/` exists
- `lib` — `{ paths, commands, config }`
- `src` — `{ constants, metadata, runner }`

## Submodules

### `lib/paths`
- `detectRepoRoot(customRoot)`
- `resolvePaths(customRoot)`
- `checkPresence(resolvedPaths)`

### `lib/commands`
- `buildCommands({ pythonBin, aiModel, venvDir })`
- `getActivationCommand(platform, venvDir)`

### `lib/config`
- `isValidHttpUrl(value)`
- `loadConfig(env, overrides)`
- `validateConfig(config)`
