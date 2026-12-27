import asyncio
import json
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE = "https://twiggygenie-production-b76a7719.up.railway.app"


def new_token(diet="veg", allergens=("peanut",), city="Bengaluru"):
    r = httpx.post(f"{BASE}/api/eval/token",
                   json={"diet": diet, "allergens": list(allergens), "city": city, "budget": 1000})
    r.raise_for_status()
    return r.json()["token"]


async def call(session, name, args=None):
    res = await session.call_tool(name, args or {})
    if res.isError:
        return {"ERROR": res.content[0].text}
    return res.structuredContent


async def main():
    token = new_token()
    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(f"{BASE}/mcp", headers=headers) as (rd, wr, _):
        async with ClientSession(rd, wr) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("tools:", [t.name for t in tools.tools])

            found = await call(s, "search_restaurants", {"max_price": 300, "min_spice": 3})
            dish = found["result"][0]["dishes"][0]
            print("picked:", dish["name"], dish["price"])

            print("cart:", (await call(s, "add_to_cart", {"dish_id": dish["dish_id"], "qty": 2}))["total"])
            print("fake place:", await call(s, "place_order", {"confirmation_id": "fake"}))

            prev = await call(s, "preview_order")
            cid = prev["confirmation_id"]
            print("preview total:", prev["cart"]["total"])

            order = await call(s, "place_order", {"confirmation_id": cid})
            print("place result:", order)
            print("placed:", order["order_id"], order["status"])
            print("reuse:", await call(s, "place_order", {"confirmation_id": cid}))
            print("track:", (await call(s, "track_order", {"order_id": order["order_id"]}))["status"])
            oid = order["order_id"]

    # a different user must not see this order
    other = {"Authorization": f"Bearer {new_token()}"}
    async with streamablehttp_client(f"{BASE}/mcp", headers=other) as (rd, wr, _):
        async with ClientSession(rd, wr) as s:
            await s.initialize()
            print("other user track:", await call(s, "track_order", {"order_id": oid}))

    r = httpx.post(f"{BASE}/mcp", json={})
    print("no token ->", r.status_code)


asyncio.run(main())