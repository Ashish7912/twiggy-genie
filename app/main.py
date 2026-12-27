from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from app.auth import router as auth_router
from app.cart import router as cart_router
from app.db import create_tables
from app.genie import router as genie_router
from app.mcp_server import mcp, mcp_app
from app.orders import router as orders_router
from app.rules import RuleError
from app.search import router as search_router

create_tables()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():  # start and stop MCP with the app
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(search_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(genie_router)


@app.exception_handler(RuleError)
def rule_error(request, error: RuleError):
    return JSONResponse(status_code=400, content={"detail": str(error)})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


# Keep this last: it answers every address not matched above (here, /mcp)
app.mount("/", mcp_app)
