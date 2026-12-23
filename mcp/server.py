"""Small, read-only MCP facade for the Dokku management skill."""
import os
import re
import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel

APP_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,62}", re.ASCII)
allowed = frozenset(filter(None, (p.strip() for p in os.getenv("DOKKU_ALLOWED_APPS", "").split(","))))
if not allowed or any(not APP_NAME.fullmatch(app) for app in allowed):
    raise SystemExit("Configure DOKKU_ALLOWED_APPS with explicit valid application names.")

# The operator chooses a locally trusted executable; callers cannot choose it.
binary = Path(os.environ.get("DOKKU_BIN", "/usr/bin/dokku"))
if not binary.is_absolute():
    raise SystemExit("DOKKU_BIN must be an absolute trusted executable path.")

server = FastMCP("dokku-readonly")
read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                            idempotentHint=True, openWorldHint=False)


def run_read(command: str, app: str) -> subprocess.CompletedProcess[str]:
    if command not in {"apps:exists", "ps:report", "resource:report"}:
        raise ValueError("Command not allowed.")
    if not APP_NAME.fullmatch(app) or app not in allowed:
        raise ValueError("Application not allowed.")
    argv = [str(binary), command, app]
    try:
        # No shell, no input, no arbitrary arguments; don't surface stderr.
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=10, check=False, text=True)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise RuntimeError("Dokku read failed.") from None
    # Dokku 0.37.7 uses exit 20 for AppDoesNotExist; other errors must fail
    # the whole read, rather than silently presenting an empty app list.
    if result.returncode != 0 and not (command == "apps:exists" and result.returncode == 20):
        raise RuntimeError("Dokku read failed.")
    if len(result.stdout) > 65536:
        raise RuntimeError("Dokku response exceeded the size limit.")
    return result


def report_fields(stdout: str, permitted: re.Pattern) -> dict[str, str]:
    fields = {}
    for line in stdout.splitlines():
        # Dokku prints aligned key: value rows. Never expose the raw report.
        key, sep, value = line.strip().partition(":")
        if sep and permitted.fullmatch(key) and len(value.strip()) <= 160:
            fields[key] = value.strip()
    return fields


@server.tool(annotations=read_only)
def list_apps() -> dict[str, list[str]]:
    """List only explicitly allowed apps that exist on the connected Dokku host."""
    return {"apps": [app for app in sorted(allowed)
                     if run_read("apps:exists", app).returncode == 0]}


class StatusResult(BaseModel):
    app: str
    status: dict[str, str]


class ResourceResult(BaseModel):
    app: str
    resources: dict[str, str]
    configured: bool


@server.tool(annotations=read_only)
def app_status(app: str) -> StatusResult:
    """Get deployed/running/process state for one allowed app; no logs or config."""
    fields = report_fields(run_read("ps:report", app).stdout,
                           re.compile(r"Deployed|Running|Processes|Status [a-z0-9_-]+ [0-9]+", re.I))
    if not fields:
        raise RuntimeError("Unrecognized Dokku process report.")
    return StatusResult(app=app, status=fields)


@server.tool(annotations=read_only)
def app_resources(app: str) -> ResourceResult:
    """Get configured resource limits and reservations for one allowed app."""
    stdout = run_read("resource:report", app).stdout
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    header = f"=====> {app} resource information"
    if not lines or lines[0] != header:
        raise RuntimeError("Unrecognized Dokku resource report.")
    fields = report_fields(stdout,
                           re.compile(r"Resource (?:limits?|reservations?|reserves?)(?: [a-z0-9_().-]+)*", re.I))
    # Dokku 0.37.7 prints exactly the header when no resources are configured.
    if not fields and lines != [header]:
        raise RuntimeError("Unrecognized Dokku resource report.")
    return ResourceResult(app=app, resources=fields, configured=bool(fields))


if __name__ == "__main__":
    server.run(transport="stdio")
