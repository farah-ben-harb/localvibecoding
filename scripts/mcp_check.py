"""Vérification stdio sans afficher le contenu reçu ni les identifiants."""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp_servers.server import TOOLS
from scripts.vault import ROOT, STATE


async def check(options):
    args = ["-I", "-B", str(ROOT / "mcp_servers/server.py")]
    if options.private:
        args.append("--private")
    STATE.mkdir(exist_ok=True)
    params = StdioServerParameters(command=sys.executable, args=args, cwd=STATE)
    tasks = [("get_project_summary", {}, False), ("read_project_documentation", {"path": "overview.md"}, False)] * 3
    tasks += [("read_project_documentation", {"path": "../overview.md"}, True),
              ("get_repository_info", {"repository": "other/repo"}, True), ("get_issue_details", {"number": 0}, True)]
    if options.github or options.private:
        tasks += [("get_repository_info", {}, False), ("list_github_issues", {}, False),
                  ("get_issue_details", {"number": options.issue}, False), ("list_pull_requests", {"state": "all"}, False),
                  ("get_pull_request_details", {"number": options.pr}, False)]
    failed = False
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await asyncio.wait_for(session.initialize(), 20)
            tools = (await asyncio.wait_for(session.list_tools(), 10)).tools
            if {tool.name for tool in tools} != TOOLS.keys():
                raise RuntimeError("Découverte")
            print("Initialisation et découverte", len(tools), flush=True)
            for name, arguments, expected_error in tasks:
                start = time.perf_counter()
                result = await session.call_tool(name, arguments, read_timeout_seconds=12)
                duration = round((time.perf_counter() - start) * 1000, 3)
                if not result.is_error:
                    TOOLS[name][1].model_validate(result.structured_content)
                failed |= result.is_error != expected_error
                print(json.dumps({"tool": name, "ms": duration, "error": result.is_error,
                                  "expected_refusal": expected_error}), flush=True)
                if result.is_error and not expected_error:
                    break
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--github", action="store_true")
    mode.add_argument("--private", action="store_true")
    parser.add_argument("--issue", type=int, default=9)
    parser.add_argument("--pr", type=int, default=8)
    try:
        sys.exit(asyncio.run(check(parser.parse_args())))
    except Exception as exc:
        sys.exit(type(exc).__name__)
