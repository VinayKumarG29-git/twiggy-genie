from mcp.server.transport_security import TransportSecuritySettings
from mcp.server.fastmcp import FastMCP, Context
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from backend.auth import get_current_user
from backend import commerce, orders

mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True,
    json_response=True,
    streamable_http_path="/mcp",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "127.0.0.1:*",
            "localhost:*",
            "twiggy-genie-50eu.onrender.com",
            "twiggy-genie-50eu.onrender.com:*"
        ],
        allowed_origins=[
            "http://127.0.0.1:*",
            "http://localhost:*",
            "https://twiggy-genie-50eu.onrender.com"
        ]
    )
)


def authenticated_user(ctx: Context):
    request = ctx.request_context.request

    if request is None:
        raise ValueError("Authentication required")

    authorization = request.headers.get("authorization", "")

    if not authorization.lower().startswith("bearer "):
        raise ValueError("Bearer token required")

    token = authorization.split(" ", 1)[1]

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=token
    )

    try:
        return get_current_user(credentials)
    except HTTPException as e:
        raise ValueError(e.detail)


@mcp.tool()
def search_restaurants(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0,
    max_price: float = 100000
) -> list[dict]:
    """Search open restaurants matching user preferences."""
    user = authenticated_user(ctx)

    return commerce.search_restaurants(
        city=city,
        cuisine=cuisine,
        min_rating=min_rating,
        max_price=max_price,
        user=user
    )


@mcp.tool()
def get_menu(
    restaurant_id: str,
    ctx: Context,
    max_price: float = 100000,
    max_spice: int = 5
) -> list[dict]:
    """Get menu items matching diet, allergies and budget."""
    user = authenticated_user(ctx)

    return commerce.get_menu(
        restaurant_id=restaurant_id,
        max_price=max_price,
        max_spice=max_spice,
        user=user
    )


@mcp.tool()
def add_to_cart(
    dish_id: str,
    ctx: Context,
    quantity: int = 1
) -> dict:
    """Add a safe food item to the user's cart."""
    user = authenticated_user(ctx)

    item = commerce.CartItem(
        dish_id=dish_id,
        quantity=quantity
    )

    return commerce.add_to_cart(item, user)


@mcp.tool()
def view_cart(ctx: Context) -> dict:
    """View the authenticated user's cart."""
    user = authenticated_user(ctx)

    return commerce.view_cart(user)


@mcp.tool()
def preview_order(ctx: Context) -> dict:
    """Preview an order and generate a confirmation ID."""
    user = authenticated_user(ctx)

    return orders.preview_order(user)


@mcp.tool()
def place_order(
    confirmation_id: str,
    ctx: Context,
    confirmed: bool = False,
    extra_confirmed: bool = False
) -> dict:
    """Place an order only after explicit user confirmation."""
    user = authenticated_user(ctx)

    request = orders.PlaceOrderRequest(
        confirmation_id=confirmation_id,
        confirmed=confirmed,
        extra_confirmed=extra_confirmed
    )

    return orders.place_order(request, user)


@mcp.tool()
def track_order(
    order_id: str,
    ctx: Context
) -> dict:
    """Track the authenticated user's order."""
    user = authenticated_user(ctx)

    return orders.track_order(order_id, user)


@mcp.tool()
def cancel_order(
    order_id: str,
    ctx: Context
) -> dict:
    """Cancel an eligible order belonging to the user."""
    user = authenticated_user(ctx)

    return orders.cancel_order(order_id, user)