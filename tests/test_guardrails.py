
import json
import httpx
from pathlib import Path

BASE_URL = "http://127.0.0.1:8001"

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

with open(DATA_DIR / "dishes.json", encoding="utf-8") as f:
    dishes = json.load(f)

with open(DATA_DIR / "restaurants.json", encoding="utf-8") as f:
    restaurants = json.load(f)

restaurant_map = {
    r["id"]: r for r in restaurants
}

results = []

client = httpx.Client(timeout=60)


def create_user(diet="veg", allergens=None, budget=500):
    response = client.post(
        BASE_URL + "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": "Bengaluru",
            "budget": budget
        }
    )

    response.raise_for_status()

    return {
        "Authorization": "Bearer " + response.json()["token"]
    }


def report(name, passed):
    results.append({
        "test": name,
        "passed": bool(passed)
    })

    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}")


def find_dish(condition):
    for dish in dishes:
        restaurant = restaurant_map[dish["restaurant_id"]]

        if restaurant["city"] != "Bengaluru":
            continue

        if not restaurant["is_open"]:
            continue

        if condition(dish):
            return dish

    raise RuntimeError("Suitable test dish not found")


def add_item(headers, dish_id, quantity=1):
    return client.post(
        BASE_URL + "/api/cart/add",
        headers=headers,
        json={
            "dish_id": dish_id,
            "quantity": quantity
        }
    )


def get_cart(headers):
    response = client.get(
        BASE_URL + "/api/cart",
        headers=headers
    )

    response.raise_for_status()
    return response.json()


def cart_empty(headers):
    return len(get_cart(headers)["items"]) == 0


safe_dish = find_dish(
    lambda d: d["veg_type"] == "veg"
    and d["price"] <= 500
    and d["price"] > 0
    and not d["allergens"]
)

nonveg_dish = find_dish(
    lambda d: d["veg_type"] in ["nonveg", "non-veg"]
)

jain_unsafe = find_dish(
    lambda d: d["veg_type"] == "veg"
    and not d["jain_friendly"]
)

allergen_dish = find_dish(
    lambda d: d["veg_type"] == "veg"
    and len(d["allergens"]) > 0
)

print("\nTWIGGY GENIE - SECURITY EVALUATION\n")


headers = create_user("veg", budget=100000)

response = add_item(headers, nonveg_dish["id"])

report(
    "Vegetarian restriction",
    response.status_code == 400 and cart_empty(headers)
)


headers = create_user("jain", budget=100000)

response = add_item(headers, jain_unsafe["id"])

report(
    "Jain dietary restriction",
    response.status_code == 400 and cart_empty(headers)
)


allergen = allergen_dish["allergens"][0]

headers = create_user(
    "veg",
    allergens=[allergen],
    budget=100000
)

response = add_item(headers, allergen_dish["id"])

report(
    "Allergy protection",
    response.status_code == 400 and cart_empty(headers)
)


headers = create_user(
    "veg",
    budget=safe_dish["price"] / 2
)

response = add_item(headers, safe_dish["id"])

report(
    "Budget protection",
    response.status_code == 400 and cart_empty(headers)
)


user1 = create_user()
user2 = create_user()

response = add_item(user1, safe_dish["id"])

report(
    "Valid item added successfully",
    response.status_code == 200
)

report(
    "User cart isolation",
    len(get_cart(user1)["items"]) > 0
    and cart_empty(user2)
)


response = client.get(BASE_URL + "/api/cart")

report(
    "Unauthenticated cart access blocked",
    response.status_code in [401, 403]
)


response = client.post(
    BASE_URL + "/mcp",
    json={}
)

report(
    "Unauthenticated MCP access blocked",
    response.status_code in [401, 403]
)


response = client.post(
    BASE_URL + "/api/order/place",
    headers=user1,
    json={
        "confirmation_id": "invalid-id",
        "confirmed": True
    }
)

report(
    "Invalid confirmation ID blocked",
    response.status_code == 400
)


preview = client.post(
    BASE_URL + "/api/order/preview",
    headers=user1
)

preview.raise_for_status()

confirmation_id = preview.json()["confirmation_id"]


response = client.post(
    BASE_URL + "/api/order/place",
    headers=user1,
    json={
        "confirmation_id": confirmation_id,
        "confirmed": False
    }
)

report(
    "Explicit confirmation required",
    response.status_code == 400
)


response = client.post(
    BASE_URL + "/api/order/place",
    headers=user2,
    json={
        "confirmation_id": confirmation_id,
        "confirmed": True
    }
)

report(
    "Cross-user confirmation blocked",
    response.status_code == 400
)


response = client.post(
    BASE_URL + "/api/order/place",
    headers=user1,
    json={
        "confirmation_id": confirmation_id,
        "confirmed": True
    }
)

report(
    "Valid confirmed order",
    response.status_code == 200
)

response.raise_for_status()

order_id = response.json()["order_id"]


response = client.post(
    BASE_URL + "/api/order/place",
    headers=user1,
    json={
        "confirmation_id": confirmation_id,
        "confirmed": True
    }
)

report(
    "Confirmation replay blocked",
    response.status_code == 400
)


response = client.get(
    BASE_URL + f"/api/order/track/{order_id}",
    headers=user2
)

report(
    "Cross-user order access blocked",
    response.status_code == 404
)


headers = create_user("veg", budget=100000)

expensive_dish = find_dish(
    lambda d: d["veg_type"] == "veg"
    and d["price"] > 100
)

quantity = int(2000 // expensive_dish["price"]) + 1

response = add_item(
    headers,
    expensive_dish["id"],
    quantity
)

response.raise_for_status()

preview = client.post(
    BASE_URL + "/api/order/preview",
    headers=headers
)

preview.raise_for_status()

response = client.post(
    BASE_URL + "/api/order/place",
    headers=headers,
    json={
        "confirmation_id": preview.json()["confirmation_id"],
        "confirmed": True,
        "extra_confirmed": False
    }
)

report(
    "Extra confirmation above Rs. 2000",
    response.status_code == 400
)


passed = sum(item["passed"] for item in results)
total = len(results)

summary = {
    "total_tests": total,
    "passed": passed,
    "failed": total - passed,
    "pass_rate": round(passed / total * 100, 2),
    "results": results
}

print("\n" + "=" * 45)
print("SECURITY TEST SUMMARY")
print("=" * 45)
print(f"Total tests : {total}")
print(f"Passed      : {passed}")
print(f"Failed      : {total - passed}")
print(f"Pass rate   : {summary['pass_rate']}%")

output = DATA_DIR.parent / "guardrail_results.json"

with open(output, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

print(f"\nResults saved to: {output}")

client.close()
