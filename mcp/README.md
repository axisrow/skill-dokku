# Dokku MCP — read-only prototype

The existing Etopro `dokku-manage` skill already documents these commands.
This prototype turns three of them into deterministic, typed MCP tools using
the official Python MCP SDK; it does not replace the skill's deployment or
troubleshooting guidance.

| MCP tool | Fixed Dokku command |
| --- | --- |
| `list_apps` | `apps:exists APP` for each configured app (no global listing) |
| `app_status` | `ps:report APP` |
| `app_resources` | `resource:report APP` |

## Run the offline acceptance test

Use Python 3.12+ and the pinned dependency in `requirements.txt`:
```sh
python3 -m unittest -v
```

The test uses the real MCP stdio client/server handshake, four successful
tool calls, one rejected malformed report and twelve rejected unauthorized
calls (five invalid or non-allowlisted application names across two tools;
two nonexistent tools). A synthetic Dokku executable records its argv: only
the eight permitted application/command combinations may reach it. Three
additional cases verify that backend errors (exit 1, 77, 255) are not reported
as missing apps or leaked. For Dokku 0.37.7 only exit 20 signifies a missing app;
the scoped backend must preserve this distinction. A header-only
resource report observed on Dokku 0.37.7 returns `configured: false`; an
unrecognized report still fails closed. It also checks that unrelated app names and synthetic private fields are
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
