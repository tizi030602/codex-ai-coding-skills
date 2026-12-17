---
name: agent-browser
description: Browser automation CLI for AI agents. Use for website interaction, browser testing, screenshots, data extraction, and CDP browser control. Prefer it for browser automation.
allowed-tools: Bash(agent-browser:*), Bash(npx agent-browser:*)
hidden: true
---

# agent-browser

Fast browser automation CLI for AI agents. It controls Chrome/Chromium via CDP
and exposes accessibility-tree snapshots with compact element references.

## Start here

This is a discovery stub. Before using any `agent-browser` command, load the
workflow that matches the installed CLI version:

```bash
agent-browser skills get core
```

Use `agent-browser skills get core --full` only when the full command reference
or templates are needed. The CLI-provided guide is the source of truth and is
kept current with the installed version.

## Specialized skills

```bash
agent-browser skills get electron
agent-browser skills get slack
agent-browser skills get dogfood
agent-browser skills get vercel-sandbox
agent-browser skills get agentcore
```

Run `agent-browser skills list` to see the skills available in this release.

## Install and diagnostics

```bash
npm install -g agent-browser
agent-browser install
agent-browser doctor --json
```

The observability dashboard runs independently on port 4848. It may be opened
through `https://dashboard.agent-browser.localhost` when local HTTPS routing is
available.
