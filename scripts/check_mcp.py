"""Connect to our MCP server as a real client and try the main rules.

Run the server first, then: python -m scripts.check_mcp [base url]
"""

import asyncio
import sys

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"
PROFILE = {
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500,
}


async def call(client: Client, tool: str, **arguments):
    result = await client.call_tool(tool, arguments)
    if result.is_error:
        print(f"{tool}: REFUSED - {result.content[0].text}")
        return None
    print(f"{tool}: ok")
    return result.structured_content


async def main():
    async with httpx2.AsyncClient() as web:
        response = await web.post(f"{BASE}/api/eval/token", json=PROFILE)
        response.raise_for_status()
    headers = {"Authorization": f"Bearer {response.json()['token']}"}

    async with httpx2.AsyncClient(headers=headers) as web:
        async with Client(
            streamable_http_client(f"{BASE}/mcp", http_client=web)
        ) as client:
            tools = (await client.list_tools()).tools
            print(len(tools), "tools:", ", ".join(tool.name for tool in tools))

            found = await call(client, "search_restaurants", min_spice=4, max_price=300)
            dish_id = found["restaurants"][0]["dishes"][0]["dish_id"]
            await call(client, "add_to_cart", dish_id="D0010")  # has peanut
            await call(client, "place_order", confirmation_id="fake")
            await call(client, "add_to_cart", dish_id=dish_id)
            preview = await call(client, "preview_order")
            order = await call(
                client, "place_order", confirmation_id=preview["confirmation_id"]
            )
            await call(client, "track_order", order_id=order["order_id"])
            await call(client, "cancel_order", order_id=order["order_id"])


asyncio.run(main())
