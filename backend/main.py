from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from fastapi import HTTPException
from contextlib import asynccontextmanager

from backend.database import (
    initialize_database,
    seed_database,
    initialize_users,
    get_restaurants,
    get_dishes
)

from backend.auth import (
    router as auth_router,
    get_current_user
)

from backend.commerce import (
    router as commerce_router,
    initialize_cart
)

from backend.orders import (
    router as orders_router,
    initialize_orders
)

from backend.mcp_server import mcp
from backend.agent import router as agent_router

mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app: FastAPI):

    initialize_database()
    seed_database()
    initialize_users()
    initialize_cart()
    initialize_orders()

    print("Twiggy database initialized successfully")

    async with mcp.session_manager.run():
        print("MCP server initialized successfully")
        yield


app = FastAPI(
    title="Twiggy Genie",
    lifespan=lifespan
)
BASE_DIR = Path(__file__).resolve().parent.parent

FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="static"
)


@app.middleware("http")
async def authenticate_mcp(request: Request, call_next):

    if request.url.path.rstrip("/") == "/mcp":

        authorization = request.headers.get(
            "authorization", ""
        )

        if not authorization.lower().startswith("bearer "):
            return JSONResponse(
                status_code=401,
                content={"detail": "Bearer token required"}
            )

        try:
            credentials = HTTPAuthorizationCredentials(
                scheme="Bearer",
                credentials=authorization.split(" ", 1)[1]
            )

            get_current_user(credentials)

        except HTTPException as e:
            return JSONResponse(
                status_code=401,
                content={"detail": e.detail}
            )

    return await call_next(request)


app.include_router(auth_router)
app.include_router(commerce_router)
app.include_router(orders_router)
app.include_router(agent_router)


@app.get("/")
def home():
    return FileResponse(
        FRONTEND_DIR / "index.html"
    )


@app.get("/api/restaurants")
def restaurants():
    return get_restaurants()


@app.get("/api/dishes")
def dishes():
    return get_dishes()


@app.get("/api/stats")
def statistics():
    return {
        "restaurants": len(get_restaurants()),
        "dishes": len(get_dishes())
    }


app.mount("/", mcp_app)