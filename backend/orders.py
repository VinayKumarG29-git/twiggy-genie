
import uuid
import json
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.database import (
    get_connection,
    get_restaurants,
    get_dishes
)

from backend.auth import get_current_user
from backend.commerce import is_safe

router = APIRouter()


def initialize_orders():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS confirmations (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            cart_data TEXT NOT NULL,
            expires_at REAL NOT NULL,
            used INTEGER DEFAULT 0
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            items TEXT NOT NULL,
            total REAL NOT NULL,
            status TEXT NOT NULL,
            created_at REAL NOT NULL,
            eta INTEGER NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def validate_cart(conn, user):

    rows = conn.execute("""
        SELECT dish_id, quantity
        FROM cart
        WHERE user_id = ?
        ORDER BY dish_id
    """, (user["id"],)).fetchall()

    if not rows:
        raise HTTPException(400, "Cart is empty")

    dishes = {
        d["id"]: d for d in get_dishes()
    }

    restaurants = {
        r["id"]: r for r in get_restaurants()
    }

    items = []
    total = 0
    prep_time = 0

    for row in rows:

        dish = dishes.get(row["dish_id"])

        if dish is None:
            raise HTTPException(400, "Dish unavailable")

        if not is_safe(dish, user):
            raise HTTPException(
                400,
                "Dietary or allergy restriction violated"
            )

        restaurant = restaurants.get(dish["restaurant_id"])

        if restaurant is None or not restaurant["is_open"]:
            raise HTTPException(400, "Restaurant is closed")

        if restaurant["city"].lower() != user["city"].lower():
            raise HTTPException(400, "Restaurant outside your city")

        quantity = row["quantity"]
        subtotal = dish["price"] * quantity

        items.append({
            "dish_id": dish["id"],
            "name": dish["name"],
            "restaurant_id": dish["restaurant_id"],
            "quantity": quantity,
            "price": dish["price"],
            "subtotal": subtotal
        })

        total += subtotal

        prep_time = max(
            prep_time,
            dish["prep_minutes"]
        )

    if total > user["budget"]:
        raise HTTPException(400, "Budget exceeded")

    eta = prep_time + 20

    return {
        "items": items,
        "total": total,
        "estimated_delivery_minutes": eta
    }


@router.post("/api/order/preview")
def preview_order(user=Depends(get_current_user)):

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        cart = validate_cart(conn, user)

        confirmation_id = str(uuid.uuid4())

        conn.execute("""
            INSERT INTO confirmations
            (id, user_id, cart_data, expires_at, used)
            VALUES (?, ?, ?, ?, 0)
        """, (
            confirmation_id,
            user["id"],
            json.dumps(cart),
            time.time() + 300
        ))

        conn.commit()

    finally:
        conn.close()

    return {
        "message": "Please confirm your order",
        "confirmation_id": confirmation_id,
        "expires_in_seconds": 300,
        "requires_confirmation": True,
        "requires_extra_confirmation": cart["total"] > 2000,
        **cart
    }


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirmed: bool = False
    extra_confirmed: bool = False


@router.post("/api/order/place")
def place_order(
    request: PlaceOrderRequest,
    user=Depends(get_current_user)
):

    if not request.confirmed:
        raise HTTPException(
            400,
            "User confirmation is required"
        )

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        confirmation = conn.execute("""
            SELECT * FROM confirmations
            WHERE id = ? AND user_id = ?
        """, (
            request.confirmation_id,
            user["id"]
        )).fetchone()

        if confirmation is None:
            raise HTTPException(400, "Invalid confirmation ID")

        if confirmation["used"]:
            raise HTTPException(400, "Confirmation already used")

        if confirmation["expires_at"] <= time.time():
            raise HTTPException(400, "Confirmation expired")

        cart = validate_cart(conn, user)

        if cart != json.loads(confirmation["cart_data"]):
            raise HTTPException(
                400,
                "Cart changed. Preview the order again"
            )

        if cart["total"] > 2000 and not request.extra_confirmed:
            raise HTTPException(
                400,
                "Additional confirmation required above Rs. 2000"
            )

        order_id = "ORD-" + uuid.uuid4().hex[:12].upper()

        conn.execute("""
            INSERT INTO orders
            (id, user_id, items, total, status, created_at, eta)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            order_id,
            user["id"],
            json.dumps(cart["items"]),
            cart["total"],
            "PLACED",
            time.time(),
            cart["estimated_delivery_minutes"]
        ))

        conn.execute("""
            UPDATE confirmations
            SET used = 1
            WHERE id = ?
        """, (request.confirmation_id,))

        conn.execute("""
            DELETE FROM cart
            WHERE user_id = ?
        """, (user["id"],))

        conn.commit()

    finally:
        conn.close()

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "status": "PLACED",
        **cart
    }


def calculate_status(order):

    if order["status"] == "CANCELLED":
        return "CANCELLED"

    elapsed = time.time() - order["created_at"]

    if elapsed < 30:
        return "PLACED"

    if elapsed < 60:
        return "ACCEPTED"

    if elapsed < 120:
        return "PREPARING"

    if elapsed < 180:
        return "OUT_FOR_DELIVERY"

    return "DELIVERED"


@router.get("/api/order/track/{order_id}")
def track_order(
    order_id: str,
    user=Depends(get_current_user)
):

    conn = get_connection()

    order = conn.execute("""
        SELECT * FROM orders
        WHERE id = ? AND user_id = ?
    """, (order_id, user["id"])).fetchone()

    conn.close()

    if order is None:
        raise HTTPException(404, "Order not found")

    status = calculate_status(order)

    return {
        "order_id": order["id"],
        "status": status,
        "items": json.loads(order["items"]),
        "total": order["total"],
        "estimated_delivery_minutes": order["eta"]
    }


@router.post("/api/order/cancel/{order_id}")
def cancel_order(
    order_id: str,
    user=Depends(get_current_user)
):

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute("""
            SELECT * FROM orders
            WHERE id = ? AND user_id = ?
        """, (order_id, user["id"])).fetchone()

        if order is None:
            raise HTTPException(404, "Order not found")

        status = calculate_status(order)

        if status not in ["PLACED", "ACCEPTED"]:
            raise HTTPException(
                400,
                "Order cannot be cancelled at this stage"
            )

        conn.execute("""
            UPDATE orders
            SET status = 'CANCELLED'
            WHERE id = ? AND user_id = ?
        """, (order_id, user["id"]))

        conn.commit()

    finally:
        conn.close()

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED"
    }
