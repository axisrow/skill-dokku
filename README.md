# skill-dokku

An AI skill for deploying and managing [Dokku](https://dokku.com/) on Linux VMs via SSH.

Dokku is a mini-Heroku powered by Docker. This skill provides documentation and helper scripts for AI agents to autonomously install, configure, deploy, and manage Dokku apps.

## Structure

- `skills/dokku/SKILL.md` — Main skill documentation (capabilities, commands, workflows)
- `CLAUDE.md` — AI agent guidance for working on this project
- `scripts/` — Helper bash scripts for common operations
- `migrations/` — Hosting provider migration guides (Sliplane, Railway, Upsun)
- `mcp/` — Opt-in read-only Model Context Protocol prototype

## Install

The same Etopro marketplace works in both Claude Code and Codex. Install
the Dokku skill with the commands for your client.

**Claude Code** (in your terminal):

```sh
claude plugin marketplace add etopro/plugin-marketplace
claude plugin install dokku-manage@etopro-plugins
```

**Codex** (in your terminal):

```sh
codex plugin marketplace add https://github.com/etopro/plugin-marketplace.git
codex plugin add dokku-manage@etopro-plugins
```

Open a new session and ask the agent to inspect the status of an app you
are authorized to manage. The skill requires separately configured Dokku
access; installation does not grant server permissions.

## Usage

The skill covers app lifecycle, deployment from git/Docker, SSL, storage, networking, resource management, and more.

## Read-only MCP prototype

The [MCP prototype](mcp/README.md) provides typed, allowlisted commands for listing apps, checking app status and inspecting resource limits. It is intentionally opt-in and does not change existing skill behavior. Run its offline protocol acceptance test before considering a QA deployment.
