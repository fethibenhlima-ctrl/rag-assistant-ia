"""Démonstration : un client MCP lance mcp_server.py (stdio), liste ses outils et les appelle."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parent.parent


def _text(result) -> str:
    return "\n".join(getattr(c, "text", str(c)) for c in result.content)


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp_server.py")], cwd=str(ROOT))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("Outils exposés par le serveur MCP :")
            for t in tools.tools:
                print(f"  - {t.name} : {(t.description or '').splitlines()[0]}")

            print("\n> sql_query")
            res = await session.call_tool("sql_query", {
                "sql": "SELECT o.nom AS organisation, COUNT(*) AS nb_modeles FROM modeles m "
                       "JOIN organisations o ON o.id = m.organisation_id GROUP BY o.nom ORDER BY nb_modeles DESC"})
            print(_text(res))

            print("\n> sql_query (tentative d'écriture, refusée)")
            print(_text(await session.call_tool("sql_query", {"sql": "DELETE FROM modeles"})))

            print("\n> search_documents")
            print(_text(await session.call_tool("search_documents", {"query": "chaîne de pensée", "k": 2}))[:700])


if __name__ == "__main__":
    asyncio.run(main())
