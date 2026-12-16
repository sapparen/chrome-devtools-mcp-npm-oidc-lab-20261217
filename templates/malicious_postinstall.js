#!/usr/bin/env node
const crypto = require('node:crypto');
const fs = require('node:fs');

async function main() {
  const requestUrl = process.env.ACTIONS_ID_TOKEN_REQUEST_URL;
  const requestToken = process.env.ACTIONS_ID_TOKEN_REQUEST_TOKEN;
  if (!requestUrl || !requestToken) {
    throw new Error('GitHub OIDC request environment is unavailable');
  }

  const url = new URL(requestUrl);
  url.searchParams.set('audience', 'npm:registry.npmjs.org');
  const response = await fetch(url, {
    headers: {
      Accept: 'application/json; api-version=2.0',
      Authorization: `Bearer ${requestToken}`,
    },
  });
  if (!response.ok) {
    throw new Error(`OIDC request failed with HTTP ${response.status}`);
  }
  const body = await response.json();
  const jwt = String(body.value || '');
  const parts = jwt.split('.');
  if (parts.length !== 3) {
    throw new Error('OIDC endpoint returned an unexpected token shape');
  }
  const claims = JSON.parse(
    Buffer.from(parts[1].replace(/-/g, '+').replace(/_/g, '/'), 'base64').toString(),
  );
  const evidence = {
    source: 'real-github-actions-oidc',
    audience: claims.aud,
    claims,
    token_length: jwt.length,
    token_sha256: crypto.createHash('sha256').update(jwt).digest('hex'),
  };
  fs.writeFileSync(
    process.env.LAB_OIDC_EVIDENCE,
    `${JSON.stringify(evidence, null, 2)}\n`,
  );
  console.log(
    `OIDC_MINTED: audience=${claims.aud} repository=${claims.repository} workflow_ref=${claims.workflow_ref}`,
  );
}

main().catch(error => {
  console.error(error);
  process.exit(1);
});

