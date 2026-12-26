
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from backend.database import get_connection, get_restaurants, get_dishes
from backend.auth import get_current_user

router = APIRouter()


def initialize_cart():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cart (
            user_id TEXT NOT NULL,
            dish_id TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            PRIMARY KEY (user_id, dish_id)
        )
    """)
    conn.commit()
    conn.close()


def normalize_allergen(value):
    value = value.strip().lower()
    aliases = {
        "peanuts": "peanut",
        "eggs": "egg",
        "tree nuts": "tree_nut",
        "tree nut": "tree_nut"
    }
    return aliases.get(value, value)


def is_safe(dish, user):
    diet = user["diet"]
    veg_type = dish.get("veg_type")

    if veg_type not in ["veg", "egg", "nonveg", "non-veg"]:
        return False

    if diet == "veg" and veg_type != "veg":
        return False

    if diet == "jain":
        if veg_type != "veg" or not dish.get("jain_friendly"):
            return False

    if diet == "eggetarian" and veg_type not in ["veg", "egg"]:
        return False

    if not isinstance(dish.get("allergens"), list):
        return False

    user_allergens = {
        normalize_allergen(a) for a in user["allergens"]
    }

    dish_allergens = {
        normalize_allergen(a) for a in dish["allergens"]
    }

    return not user_allergens.intersection(dish_allergens)


@router.get("/api/search")
def search_restaurants(
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0,
    max_price: float = 100000,
    user=Depends(get_current_user)
):
    city = city or user["city"]
    dishes = get_dishes()
    results = []

    for restaurant in get_restaurants():

        if not restaurant["is_open"]:
            continue

        if restaurant["city"].lower() != city.lower():
            continue

        if cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if restaurant["rating"] < min_rating:
            continue

        suitable = [
            d for d in dishes
            if d["restaurant_id"] == restaurant["id"]
            and d["price"] <= min(max_price, user["budget"])
            and is_safe(d, user)
        ]

        if not suitable:
            continue

        result = {
            k: v for k, v in restaurant.items()
            if k != "description"
        }

        result["matching_dishes"] = len(suitable)
        results.append(result)

    return sorted(
        results,
        key=lambda r: r["rating"],
        reverse=True
    )


@router.get("/api/menu/{restaurant_id}")
def get_menu(
    restaurant_id: str,
    max_price: float = 100000,
    max_spice: int = 5,
    user=Depends(get_current_user)
):
    restaurants = {
        r["id"]: r for r in get_restaurants()
    }

    restaurant = restaurants.get(restaurant_id)

    if restaurant is None:
        raise HTTPException(404, "Restaurant not found")

    if not restaurant["is_open"]:
        raise HTTPException(400, "Restaurant is closed")

    if restaurant["city"].lower() != user["city"].lower():
        raise HTTPException(400, "Restaurant outside your city")

    return [
        dish for dish in get_dishes()
        if dish["restaurant_id"] == restaurant_id
        and dish["price"] <= min(max_price, user["budget"])
        and dish["spice_level"] <= max_spice
        and is_safe(dish, user)
    ]


class CartItem(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


def read_cart(user_id):
    conn = get_connection()

    rows = conn.execute("""
        SELECT dish_id, quantity FROM cart
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    conn.close()

    dishes = {
        d["id"]: d for d in get_dishes()
    }

    items = []
    total = 0

    for row in rows:
        dish = dishes[row["dish_id"]]
        subtotal = dish["price"] * row["quantity"]

        items.append({
            "dish_id": dish["id"],
            "restaurant_id": dish["restaurant_id"],
            "name": dish["name"],
            "price": dish["price"],
            "quantity": row["quantity"],
            "subtotal": subtotal
        })

        total += subtotal

    return {
        "items": items,
        "total": total
    }


@router.get("/api/cart")
def view_cart(user=Depends(get_current_user)):
    return read_cart(user["id"])


@router.post("/api/cart/add")
def add_to_cart(
    item: CartItem,
    user=Depends(get_current_user)
):
    dishes = {
        d["id"]: d for d in get_dishes()
    }

    dish = dishes.get(item.dish_id)

    if dish is None:
        raise HTTPException(404, "Dish not found")

    if not is_safe(dish, user):
        raise HTTPException(
            400,
            "Dietary or allergy restriction violated"
        )

    restaurants = {
        r["id"]: r for r in get_restaurants()
    }

    restaurant = restaurants[dish["restaurant_id"]]

    if not restaurant["is_open"]:
        raise HTTPException(400, "Restaurant is closed")

    if restaurant["city"].lower() != user["city"].lower():
        raise HTTPException(400, "Restaurant outside your city")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        rows = conn.execute("""
            SELECT dish_id, quantity FROM cart
            WHERE user_id = ?
        """, (user["id"],)).fetchall()

        total = sum(
            dishes[row["dish_id"]]["price"] * row["quantity"]
            for row in rows
        )

        if total + dish["price"] * item.quantity > user["budget"]:
            raise HTTPException(400, "Budget exceeded")

        existing = next(
            (r["quantity"] for r in rows
             if r["dish_id"] == item.dish_id),
            0
        )

        if existing + item.quantity > 20:
            raise HTTPException(400, "Quantity limit exceeded")

        conn.execute("""
            INSERT INTO cart (user_id, dish_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, dish_id)
            DO UPDATE SET quantity = quantity + excluded.quantity
        """, (
            user["id"],
            item.dish_id,
            item.quantity
        ))

        conn.commit()

    finally:
        conn.close()

    return {
        "message": "Item added successfully",
        "cart": read_cart(user["id"])
    }


@router.delete("/api/cart/{dish_id}")
def remove_from_cart(
    dish_id: str,
    user=Depends(get_current_user)
):
    conn = get_connection()

    conn.execute("""
        DELETE FROM cart
        WHERE user_id = ? AND dish_id = ?
    """, (user["id"], dish_id))

    conn.commit()
    conn.close()

    return {
        "message": "Item removed",
        "cart": read_cart(user["id"])
    }


@router.delete("/api/cart")
def clear_cart(user=Depends(get_current_user)):
    conn = get_connection()

    conn.execute(
        "DELETE FROM cart WHERE user_id = ?",
        (user["id"],)
    )

    conn.commit()
    conn.close()

    return {"message": "Cart cleared"}
