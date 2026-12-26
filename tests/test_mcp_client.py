import asyncio
import json
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE_URL = "https://twiggy-genie-50eu.onrender.com"


async def main():

    profile = {
        "diet": "veg",
        "allergens": ["peanuts"],
        "city": "Bengaluru",
        "budget": 500
    }

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{BASE_URL}/api/eval/token",
            json=profile
        )

        response.raise_for_status()
        token = response.json()["token"]

    print("Authentication successful")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        f"{BASE_URL}/mcp",
        headers=headers
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            print("\nMCP connection successful")

            tools = await session.list_tools()

            print("\nAvailable MCP tools:")

            for i, tool in enumerate(tools.tools, 1):
                print(f"{i}. {tool.name}")

            print("\nSearching restaurants...")

            result = await session.call_tool(
                "search_restaurants",
                arguments={
                    "city": "Bengaluru",
                    "cuisine": "South Indian",
                    "max_price": 500
                }
            )

            if result.isError:
                raise RuntimeError(str(result.content))

            print(json.dumps(
                result.model_dump(mode="json"),
                indent=2
            ))

            print("\nChecking cart...")

            cart = await session.call_tool(
                "view_cart",
                arguments={}
            )

            if cart.isError:
                raise RuntimeError(str(cart.content))

            print(json.dumps(
                cart.model_dump(mode="json"),
                indent=2
            ))

            print("\nMCP client test completed successfully")


if __name__ == "__main__":
    asyncio.run(main())