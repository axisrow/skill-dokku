"""End-to-end MCP protocol tests with a synthetic local Dokku executable."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).parent.resolve()
FAKE = '''#!/usr/bin/env python3
import json, os, sys
with open(os.environ["DOKKU_TEST_LOG"], "a") as out:
    out.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:] == ["apps:exists", "absent-app"]:
    print(" !     App absent-app does not exist", file=sys.stderr)
    sys.exit(20)
elif sys.argv[1:] == ["apps:exists", "qa-alpha"]:
    if "DOKKU_TEST_EXISTS_ERROR" in os.environ:
        print("private backend error: must-not-leak", file=sys.stderr)
        sys.exit(int(os.environ["DOKKU_TEST_EXISTS_ERROR"]))
    print("third-party-prod")
elif sys.argv[1:] in (["apps:exists", "qa-beta"], ["apps:exists", "qa-malformed"]):
    pass
elif sys.argv[1:] == ["ps:report", "qa-alpha"]:
    print("=====> qa-alpha ps information\\n       Deployed: true\\n       Running: true\\n       Processes: 1\\n       Status web 1: running (CID: abc)\\n       Private token: must-not-leak")
elif sys.argv[1:] == ["resource:report", "qa-alpha"]:
    print("=====> qa-alpha resource information")
elif sys.argv[1:] == ["resource:report", "qa-malformed"]:
    print("unexpected output without report header")
elif sys.argv[1:] == ["resource:report", "qa-beta"]:
    print("=====> qa-beta resource information\\n       Resource limits cpu: 0.5\\n       Resource limits memory: 256\\n       Resource reservations memory: 128\\n       Private token: must-not-leak")
else:
    print("unsafe call detected", file=sys.stderr)
    sys.exit(1)
'''


class ProtocolTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio_mcp(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            script, log = root / "dokku", root / "calls.jsonl"
            script.write_text(FAKE)
            script.chmod(0o700)
            env = dict(os.environ, DOKKU_ALLOWED_APPS="qa-alpha,qa-beta,qa-malformed,absent-app",
                       DOKKU_BIN=str(script), DOKKU_TEST_LOG=str(log))
            params = StdioServerParameters(command=sys.executable,
                                           args=[str(HERE / "server.py")],
                                           env=env, cwd=work)
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = (await session.list_tools()).tools
                    self.assertEqual({t.name for t in tools}, {"list_apps", "app_status", "app_resources"})
                    self.assertTrue(all(t.annotations.readOnlyHint and not t.annotations.destructiveHint for t in tools))
                    result = await session.call_tool("list_apps", {})
                    self.assertFalse(result.isError)
                    self.assertEqual(result.structuredContent, {"apps": ["qa-alpha", "qa-beta", "qa-malformed"]})
                    status = await session.call_tool("app_status", {"app": "qa-alpha"})
                    self.assertFalse(status.isError)
                    self.assertEqual(status.structuredContent["status"]["Running"], "true")
                    self.assertNotIn("must-not-leak", str(status))
                    resources = await session.call_tool("app_resources", {"app": "qa-beta"})
                    self.assertFalse(resources.isError)
                    self.assertEqual(resources.structuredContent["resources"]["Resource limits memory"], "256")
                    empty = await session.call_tool("app_resources", {"app": "qa-alpha"})
                    self.assertFalse(empty.isError)
                    self.assertEqual(empty.structuredContent, {"app": "qa-alpha", "resources": {}, "configured": False})
                    self.assertTrue(resources.structuredContent["configured"])
                    self.assertTrue((await session.call_tool("app_resources", {"app": "qa-malformed"})).isError)
                    self.assertNotIn("must-not-leak", str(resources))
                    for invalid in ("third-party-prod", "-x", "qa-alpha;whoami", "qa-alpha\n", "../qa-alpha"):
                        for tool in ("app_status", "app_resources"):
                            self.assertTrue((await session.call_tool(tool, {"app": invalid})).isError)
                    self.assertTrue((await session.call_tool("shell", {"command": "ls"})).isError)
                    self.assertTrue((await session.call_tool("apps:destroy", {"app": "qa-alpha"})).isError)
            self.assertEqual([json.loads(line) for line in log.read_text().splitlines()],
                             [["apps:exists", "absent-app"], ["apps:exists", "qa-alpha"],
                              ["apps:exists", "qa-beta"], ["apps:exists", "qa-malformed"],
                              ["ps:report", "qa-alpha"], ["resource:report", "qa-beta"],
                              ["resource:report", "qa-alpha"], ["resource:report", "qa-malformed"]])

    async def test_list_does_not_hide_backend_errors(self):
        for exit_code in (1, 77, 255):
            with self.subTest(exit_code=exit_code), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                script, log = root / "dokku", root / "calls.jsonl"
                script.write_text(FAKE)
                script.chmod(0o700)
                params = StdioServerParameters(
                    command=sys.executable, args=[str(HERE / "server.py")],
                    env=dict(os.environ, DOKKU_ALLOWED_APPS="qa-alpha",
                             DOKKU_BIN=str(script), DOKKU_TEST_LOG=str(log),
                             DOKKU_TEST_EXISTS_ERROR=str(exit_code)), cwd=work)
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.call_tool("list_apps", {})
                        self.assertTrue(result.isError)
                        self.assertNotIn("must-not-leak", str(result))
                self.assertEqual([json.loads(line) for line in log.read_text().splitlines()],
                                 [["apps:exists", "qa-alpha"]])


if __name__ == "__main__":
    unittest.main()
