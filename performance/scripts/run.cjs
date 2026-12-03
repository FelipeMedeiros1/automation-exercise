const { spawnSync } = require('node:child_process');
const { existsSync, readdirSync, mkdirSync } = require('node:fs');
const path = require('node:path');
const { randomUUID } = require('node:crypto');

const root = path.resolve(__dirname, '..');
const mode = process.argv[2];
if (!['smoke', 'closed', 'open'].includes(mode)) throw new Error('Modo inválido');
const tools = path.resolve(root, '../.tools/k6');
const local = existsSync(tools)
  ? readdirSync(tools).map(dir => path.join(tools, dir, 'k6.exe')).find(existsSync)
  : undefined;
mkdirSync(path.join(root, 'results'), { recursive: true });
const result = spawnSync(process.env.K6_BIN || local || 'k6', [
  'run', '--summary-export', `results/${mode}-summary.json`,
  'test/k6/main.js',
], {
  cwd: root, stdio: 'inherit',
  env: { ...process.env, MODE: mode, RUN_ID: process.env.RUN_ID || randomUUID() },
});
if (result.error) console.error('Instale o k6 ou defina K6_BIN:', result.error.message);
process.exit(result.status ?? 1);
