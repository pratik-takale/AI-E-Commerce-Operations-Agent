from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, Request
from app.middleware.request_context import (
    RequestContextMiddleware,
    unexpected_error_handler,
)
from fastapi.responses import JSONResponse, RedirectResponse
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.api.routes import payments
from app.api.routes import auth, chat, inventory,admin, orders, products, support ,documents,monitoring
from app.config import settings
from app.database import get_db
from app.redis_client import get_redis
import threading
from contextlib import asynccontextmanager
from app.middleware.request_context import RequestContextMiddleware
from app.services import agent_log_service, embedding_service
from fastapi.staticfiles import StaticFiles
from app.services import image_service
from app.utils.logging_config import configure_logging
tags_metadata = [
    {"name": "Health", "description": "Check that the server, database and Redis are running"},
    {"name": "Auth", "description": "Registration, login and current user"},
    {"name": "Products", "description": "Product list, search and admin management"},
    {"name": "Inventory", "description": "Stock check and admin stock update"},
    {"name": "Orders", "description": "Orders, status and cancellation"},
    {"name": "Chat", "description": "Chat sessions stored in Redis"},
    {"name": "Support", "description": "Support Agent, tickets and ticket workflow"},
    {"name": "Documents", "description": "Upload company documents and search them (RAG)"},
    {"name": "Admin", "description": "Dashboard statistics and admin lists"},
    {
    "name": "Payments",
    "description": "Secure checkout and payment management",
},

]
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the embedding model in the background so the first question is fast
    if settings.RAG_ENABLED and settings.EMBEDDING_PROVIDER == "local":
        threading.Thread(target=embedding_service.warm_up, daemon=True).start()
            # Remove logs older than the retention period (runs in the background)
    threading.Thread(target=agent_log_service.purge_old, daemon=True).start()
    yield
configure_logging(settings.LOG_LEVEL)
app = FastAPI(lifespan=lifespan,
    title=settings.APP_NAME,
    description="AI-powered e-commerce operations platform with specialized agents. "
                "All sample records are DEMO data. "
                "Use the Authorize button and paste the token from /auth/login.",
    version=settings.APP_VERSION,
    openapi_tags=tags_metadata,
    docs_url="/docs",
    redoc_url="/redoc",
    
)

# Allow the React frontend to call this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if settings.ENVIRONMENT == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response
# Uploaded product images are served from /media
image_service.ensure_dirs()
app.mount("/media", StaticFiles(directory=image_service.upload_root()), name="media")

@app.exception_handler(RedisError)
async def redis_unavailable_handler(request: Request, exc: RedisError):
    """If Redis is down, return a clear 503 instead of a crash."""
    return JSONResponse(
        status_code=503,
        content={
            "detail": {
                "code": "REDIS_UNAVAILABLE",
                "message": "Session store is temporarily unavailable. Please try again.",
            }
        },
    )


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "AI E-Commerce Agent"}


@app.get("/health/db", tags=["Health"])
def health_check_db(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "healthy", "database": "connected"}


@app.get("/health/redis", tags=["Health"])
def health_check_redis():
    get_redis().ping()
    return {"status": "healthy", "redis": "connected"}


PREFIX = "/api/v1"
app.include_router(auth.router, prefix=f"{PREFIX}/auth", tags=["Auth"])
app.include_router(products.router, prefix=f"{PREFIX}/products", tags=["Products"])
app.include_router(inventory.router, prefix=f"{PREFIX}/inventory", tags=["Inventory"])
app.include_router(orders.router, prefix=f"{PREFIX}/orders", tags=["Orders"])
app.include_router(chat.router, prefix=f"{PREFIX}/chat", tags=["Chat"])
app.include_router(support.router, prefix=f"{PREFIX}/support", tags=["Support"])
app.include_router(documents.router, prefix=f"{PREFIX}/documents", tags=["Documents"])
app.include_router(admin.router, prefix=f"{PREFIX}/admin", tags=["Admin"])
app.include_router(monitoring.router, prefix=f"{PREFIX}/admin/monitoring", tags=["Admin"])
app.add_middleware(RequestContextMiddleware)
app.add_exception_handler(
    Exception,
    unexpected_error_handler,
)
app.include_router(
    payments.router,
    prefix=f"{PREFIX}/payments",
    tags=["Payments"],
)