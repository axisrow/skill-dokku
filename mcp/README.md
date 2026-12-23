# Dokku MCP — read-only prototype

The existing Etopro `dokku-manage` skill already documents these commands.
This prototype turns three of them into deterministic, typed MCP tools using
the official Python MCP SDK; it does not replace the skill's deployment or
troubleshooting guidance.

| MCP tool | Fixed Dokku command |
| --- | --- |
| `list_apps` | `apps:list` (filtered to configured apps) |
| `app_status` | `ps:report APP` |
| `app_resources` | `resource:report APP` |

## Run the offline acceptance test

Use Python 3.12+ and the pinned dependency in `requirements.txt`:
```sh
python3 -m unittest -v
```

The test uses the real MCP stdio client/server handshake, three successful
tool calls and twelve rejected calls (five invalid or non-allowlisted
application names across two tools; two nonexistent tools). A synthetic
Dokku executable records its argv: only the three permitted calls may reach
it. It also checks that unrelated app names and synthetic private fields are
not in the responses. No network or real Dokku server is used.

## Configuration

`DOKKU_ALLOWED_APPS` is a comma-separated operator-maintained application
allowlist. Empty or malformed entries fail closed. `DOKKU_BIN` defaults to
`/usr/bin/dokku` and is a trusted absolute executable selected by the
operator, never by an MCP request. `python3 server.py` starts stdio only.

This is **not ready for live deployment**. Verify the actual installed
Dokku version's report schemas on a QA fixture first. This tool boundary
does not by itself provide OS authorization: the next stage must enforce
the same allowlist on the server under a separate, least-privilege
identity, and expose MCP only through an authenticated transport (reuse
the existing signed HTTPS bridge pattern where appropriate). Do not
forward a Docker socket, an unrestricted SSH key, raw logs, configs or
environment variables. No production services, credentials or ports
were changed in this prototype.
