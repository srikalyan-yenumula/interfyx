"""FastAPI application entry point."""
import logging
import sys
from time import perf_counter
from uuid import uuid4
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from authlib.jose import jwt
from authlib.jose.errors import JoseError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.database import engine, check_db_state
from app.routers import auth, experiences, comments, profiles, chat, admin, notifications, colleges, realtime, prep_hub
from app.config import get_settings
from app.core.exceptions import StartupError
from app.core.logging import configure_logging
from app.core.observability import configure_observability
from app.models.user import User
from app.services.prep_hub_service import (
    DEFAULT_THEME_LIMIT,
    DEFAULT_THEME_PROBLEM_LIMIT,
    get_company_topic_context,
    get_dsa_overview,
    get_filter_metadata,
    get_theme_page,
    parse_csv_param,
)
from app.utils.security import get_optional_current_user

# 1. Configure Logging immediately
configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()
configure_observability(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Strict Application Lifespan Events.
    
    1. Validate Environment (Implicit via get_settings)
    2. Check Database Connectivity
    3. Verify Migration State
    4. Start Application
    """
    try:
        logger.info("Starting Application Startup Checks...")
        
        # database and migration checks
        check_db_state(engine)
        
        logger.info("All startup checks passed. Application is ready.")
        yield
        
    except StartupError as e:
        logger.critical(f"STARTUP FAILURE: {e}")
        sys.exit(1)
    except Exception as e:
        logger.critical(f"UNEXPECTED STARTUP FAILURE: {e}", exc_info=True)
        sys.exit(1)


# Create FastAPI app
app = FastAPI(
    title="Interfyx",
    description="Interfyx interview experience and networking platform",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
# In production, this should be restrictive
origins = settings.cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

if settings.allowed_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

# Render/edge proxy aware request handling for secure scheme and source IP.
if settings.is_runtime_hardened:
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

# Session Middleware (Required for Google OAuth)
from starlette.middleware.sessions import SessionMiddleware
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    https_only=settings.is_production,
    same_site="lax",
    session_cookie="interfyx_session",
    max_age=settings.access_token_expire_minutes * 60,
)

# Constants for templates
templates = Jinja2Templates(directory="templates")
templates.env.globals["sentry_dsn_frontend"] = settings.sentry_dsn_frontend
templates.env.globals["app_env"] = settings.env
templates.env.globals["static_asset_version"] = settings.static_asset_version

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include routers
app.include_router(auth.router)
app.include_router(experiences.router)
app.include_router(comments.router)
app.include_router(profiles.router)
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(notifications.router)
app.include_router(colleges.router)
app.include_router(realtime.router)
app.include_router(prep_hub.router)

# Request logging + security headers
@app.middleware("http")
async def request_context_and_security_headers(request: Request, call_next):
    def get_user_context() -> str | None:
        auth_header = request.headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return None
        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return None
        try:
            claims = jwt.decode(token, settings.jwt_secret_key)
            if claims.header.get("alg") != settings.jwt_algorithm:
                return None
            claims.validate()
            payload = dict(claims)
            sub = payload.get("sub")
            return str(sub) if sub else None
        except JoseError:
            return None

    request_id = request.headers.get("x-request-id") or str(uuid4())
    request.state.request_id = request_id
    started = perf_counter()
    user_id = get_user_context()
    response = await call_next(request)
    latency_ms = round((perf_counter() - started) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://browser.sentry-cdn.com https://cdn.tailwindcss.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data:; "
        "connect-src 'self' https: wss: ws:; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if settings.is_runtime_hardened and request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"

    logger.info(
        "request_completed",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "latency_ms": latency_ms,
            "user_id": user_id,
        },
    )
    return response


# --- Global Exception Handlers ---

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Catch-all exception handler to prevent leak of internal details.
    """
    logger.error(f"Global Exception: {exc}", exc_info=True)
    if settings.is_production:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal Server Error"}
        )
    raise exc  # Re-raise in development for debug view


# --- Page Routes (UI) ---

@app.get("/")
async def home(request: Request):
    """Home page - redirects to feed."""
    return templates.TemplateResponse("experiences/feed.html", {"request": request})


@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse("auth/login.html", {"request": request})


@app.get("/register")
async def register_page(request: Request):
    return templates.TemplateResponse("auth/login.html", {"request": request})


@app.get("/onboarding")
async def onboarding_page(request: Request):
    return templates.TemplateResponse("auth/onboarding.html", {"request": request})


@app.get("/feed")
async def feed_page(request: Request):
    return templates.TemplateResponse("experiences/feed.html", {"request": request})


@app.get("/prep-hub")
async def prep_hub_page(request: Request):
    return templates.TemplateResponse("prep_hub/index.html", {"request": request})


@app.get("/prep-hub/{company_slug}/{topic_slug}")
async def prep_hub_topic_page(
    request: Request,
    company_slug: str,
    topic_slug: str,
    current_user: User | None = Depends(get_optional_current_user),
):
    company_name, topic_name, dataset = get_company_topic_context(company_slug, topic_slug)
    if not company_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found",
        )

    if not topic_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic not found",
        )

    if topic_slug != "dsa-questions":
        return templates.TemplateResponse(
            "prep_hub/topic_coming_soon.html",
            {
                "request": request,
                "company_name": company_name,
                "selected_topic_name": topic_name,
            },
        )

    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic data not found",
        )

    category = request.query_params.get("category", "all")
    selected_themes = parse_csv_param(request.query_params.get("themes"))
    selected_roles = parse_csv_param(request.query_params.get("roles"))
    selected_difficulty = request.query_params.get("difficulty", "all")
    selected_sort_by_weight = str(
        request.query_params.get("sort_by_weight", "")
    ).strip().lower() in {"1", "true", "yes", "on"}
    try:
        selected_frequency = float(request.query_params.get("frequency", ""))
    except (TypeError, ValueError):
        selected_frequency = None
    if selected_frequency is not None and selected_frequency <= 0:
        selected_frequency = None
    try:
        page = int(request.query_params.get("page", "1"))
    except (TypeError, ValueError):
        page = 1
    page = max(1, page)
    theme_offset = (page - 1) * DEFAULT_THEME_LIMIT

    dsa_overview = get_dsa_overview(company_slug, topic_slug) or {}
    filter_metadata = get_filter_metadata(
        company_slug,
        topic_slug,
        guest_mode=current_user is None,
    ) or {
        "categories": [],
        "themes": [],
        "roles": [],
        "difficulties": [],
    }
    initial_theme_page = get_theme_page(
        company_slug=company_slug,
        topic_slug=topic_slug,
        category=category,
        themes=selected_themes,
        roles=selected_roles,
        difficulty=selected_difficulty,
        frequency=selected_frequency,
        sort_by_weight=selected_sort_by_weight,
        offset=theme_offset,
        limit=DEFAULT_THEME_LIMIT,
        problem_limit=DEFAULT_THEME_PROBLEM_LIMIT,
        guest_mode=current_user is None,
    )
    if initial_theme_page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic data not found",
        )

    return templates.TemplateResponse(
        "prep_hub/topic_placeholder.html",
        {
            "request": request,
            "company_name": company_name,
            "selected_topic_name": topic_name,
            "company_slug": company_slug,
            "topic_slug": topic_slug,
            "dsa_overview": dsa_overview,
            "filter_metadata": filter_metadata,
            "initial_theme_page": initial_theme_page,
            "theme_page_size": DEFAULT_THEME_LIMIT,
            "problem_page_size": DEFAULT_THEME_PROBLEM_LIMIT,
        },
    )


@app.get("/experience/new")
async def create_experience_page(request: Request):
    return templates.TemplateResponse("experiences/create.html", {"request": request})


@app.get("/experience/{experience_id}")
async def experience_detail_page(request: Request, experience_id: str):
    return templates.TemplateResponse("experiences/detail.html", {
        "request": request,
        "experience_id": experience_id
    })


@app.get("/profile/{user_id}")
async def profile_page(request: Request, user_id: str):
    return templates.TemplateResponse("profiles/profile.html", {
        "request": request,
        "user_id": user_id
    })


@app.get("/chat")
async def chat_page(request: Request):
    return templates.TemplateResponse("chat/inbox.html", {"request": request})


@app.get("/admin")
async def admin_page(request: Request):
    return templates.TemplateResponse("admin/dashboard.html", {"request": request})


@app.get("/admin/users/{user_id}")
async def admin_user_detail_page(request: Request, user_id: str):
    return templates.TemplateResponse("admin/user_detail.html", {
        "request": request,
        "user_id": user_id
    })


@app.get("/saved")
async def saved_experiences_page(request: Request):
    return templates.TemplateResponse("experiences/saved.html", {"request": request})


@app.get("/my-experiences")
async def my_experiences_page(request: Request):
    return templates.TemplateResponse("experiences/my_experiences.html", {"request": request})


@app.get("/notifications")
async def notifications_page(request: Request):
    return templates.TemplateResponse("notifications/index.html", {"request": request})


@app.get("/guidelines")
async def guidelines_page(request: Request):
    return templates.TemplateResponse("guidelines.html", {"request": request})


@app.get("/privacy")
async def privacy_page(request: Request):
    return templates.TemplateResponse("privacy.html", {"request": request})


@app.get("/about")
async def about_page(request: Request):
    return templates.TemplateResponse("about.html", {"request": request})


# --- Health Check ---

@app.get("/health")
async def health_check():
    """
    Strict Health Check.
    
    Returns 503 if DB is unhealthy or migrations mismatch.
    """
    health_status = {
        "status": "unhealthy",
        "db": "disconnected",
        "migrations": "unknown"
    }
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    
    try:
        check_db_state(engine)
        health_status = {
            "status": "ok",
            "db": "connected",
            "migrations": "up_to_date"
        }
        status_code = status.HTTP_200_OK
    except StartupError as e:
        health_status["error"] = str(e)
        logger.warning(f"Health check failed: {e}")
    except Exception as e:
        health_status["error"] = str(e)
        logger.error(f"Health check exception: {e}")

    return JSONResponse(status_code=status_code, content=health_status)

