# ChromeDevTools MCP npm OIDC boundary lab

This researcher-owned repository reproduces the release-channel boundary used by
`ChromeDevTools/chrome-devtools-mcp` without accessing the target repository,
the real npm registry, or any Google credential.

The same job has `id-token: write`. It runs the unchanged command
`npm install -g npm@latest`, resolves that command through a loopback registry,
and invokes `npm publish --provenance --access public`.

The benign control serves synthetic `npm` 12.2.3, matching the public latest
release observed during reconnaissance. A second control keeps the higher
synthetic `npm` 12.2.4 as registry latest while using a preinstalled exact
12.2.3 binary and omitting `npm install -g npm@latest`; the malicious release
is therefore available but cannot enter the job.

The exploit phase restores the unchanged `npm install -g npm@latest` command.
It selects higher npm 12.2.4, whose postinstall requests the real ephemeral
GitHub OIDC identity for audience `npm:registry.npmjs.org`. The higher package
then replaces the staged package payload and delivers it to an isolated
publication sink with a synthetic publication token.

No real npm package, token, repository, or registry state is modified.
