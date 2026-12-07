import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = fs.realpathSync.native(path.resolve(scriptDir, '..'));
const require = createRequire(path.join(frontendRoot, 'package.json'));

const vitestPkgPath = fs.realpathSync.native(require.resolve('vitest/package.json'));
const vitestCli = fs.realpathSync.native(path.join(path.dirname(vitestPkgPath), 'vitest.mjs'));

const userArgs = process.argv.slice(2);
const vitestArgs = userArgs[0] === 'run' ? userArgs : ['run', ...userArgs];

const result = spawnSync(process.execPath, [vitestCli, ...vitestArgs], {
  cwd: frontendRoot,
  stdio: 'inherit',
});

if (result.error) {
  console.error(result.error);
  process.exit(1);
}

process.exit(result.status ?? 1);
