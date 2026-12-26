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

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        f"{BASE_URL}/mcp",
        headers=headers
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            async def call(name, arguments=None):

                result = await session.call_tool(
                    name,
                    arguments=arguments or {}
                )

                if result.isError:
                    raise RuntimeError(str(result.content))

                data = result.structuredContent

                if data is None:
                    data = json.loads(result.content[0].text)

                print(f"\n{name}: SUCCESS")
                print(json.dumps(data, indent=2))

                return data

            await call("search_restaurants", {
                "city": "Bengaluru",
                "cuisine": "South Indian"
            })

            await call("get_menu", {
                "restaurant_id": "R001"
            })

            await call("add_to_cart", {
                "dish_id": "D0001",
                "quantity": 1
            })

            await call("view_cart")

            preview = await call("preview_order")

            confirmation_id = preview["confirmation_id"]

            rejected = await session.call_tool(
                "place_order",
                arguments={
                    "confirmation_id": confirmation_id,
                    "confirmed": False
                }
            )

            assert rejected.isError, "Unconfirmed order was accepted"

            print("\nUnconfirmed order correctly rejected")

            order = await call("place_order", {
                "confirmation_id": confirmation_id,
                "confirmed": True,
                "extra_confirmed": False
            })

            order_id = order["order_id"]

            await call("track_order", {
                "order_id": order_id
            })

            await call("cancel_order", {
                "order_id": order_id
            })

            tracked = await call("track_order", {
                "order_id": order_id
            })

            assert tracked["status"] == "CANCELLED"

            print("\nALL 8 MCP TOOLS WORKING SUCCESSFULLY")


if __name__ == "__main__":
    asyncio.run(main())