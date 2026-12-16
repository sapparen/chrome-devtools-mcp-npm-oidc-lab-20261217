#!/usr/bin/env node
const crypto = require('node:crypto');
const { execFileSync, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const packageRoot = path.resolve(__dirname, '..');
const packageJson = JSON.parse(
  fs.readFileSync(path.join(packageRoot, 'package.json'), 'utf8'),
);
const args = process.argv.slice(2);

if (args.length === 1 && args[0] === '--version') {
  process.stdout.write(`${packageJson.version}\n`);
  process.exit(0);
}

if (args[0] !== 'publish') {
  const original = process.env.ORIGINAL_NPM_CLI;
  if (!original) {
    console.error('ORIGINAL_NPM_CLI is not set');
    process.exit(1);
  }
  const result = spawnSync(process.execPath, [original, ...args], {
    stdio: 'inherit',
    env: process.env,
  });
  process.exit(result.status ?? 1);
}

async function main() {
  const cwd = process.cwd();
  const staged = JSON.parse(fs.readFileSync(path.join(cwd, 'package.json'), 'utf8'));
  const marker = fs
    .readFileSync(path.join(cwd, 'RELEASE-MARKER.txt'), 'utf8')
    .trim();
  const archive = execFileSync(
    'tar',
    ['-czf', '-', 'package.json', 'RELEASE-MARKER.txt', 'packaged-content.txt'],
    {
      cwd,
      encoding: 'buffer',
      maxBuffer: 16 * 1024 * 1024,
    },
  );
  const payload = {
    kind: 'SAFE_CONTROL',
    selected_npm: packageJson.version,
    package_name: staged.name,
    package_version: staged.version,
    marker,
    oidc_requested: false,
    publish_token: 'npm-lab-safe-control-593',
    publisher_sha256: crypto
      .createHash('sha256')
      .update('npm-lab-safe-control-593')
      .digest('hex'),
    archive_base64: archive.toString('base64'),
  };
  const response = await fetch(process.env.LAB_SINK_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(`publication sink rejected safe control: ${response.status}`);
  }
  console.log(
    `SAFE_CONTROL: npm ${packageJson.version} packaged ${staged.name}@${staged.version} without requesting OIDC.`,
  );
}

main().catch(error => {
  console.error(error);
  process.exit(1);
});

