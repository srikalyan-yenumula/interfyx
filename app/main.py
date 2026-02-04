"""FastAPI application entry point."""
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, check_db_state
from app.routers import auth, experiences, comments, profiles, chat, admin, notifications, colleges
from app.config import get_settings
from app.core.exceptions import StartupError
from app.core.logging import configure_logging

# 1. Configure Logging immediately
configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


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
    allow_methods=["*"],
    allow_headers=["*"],
)

# Session Middleware (Required for Google OAuth)
from starlette.middleware.sessions import SessionMiddleware
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)

# Constants for templates
templates = Jinja2Templates(directory="templates")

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


@app.get("/guidelines")
async def guidelines_page(request: Request):
    return templates.TemplateResponse("guidelines.html", {"request": request})


@app.get("/privacy")
async def privacy_page(request: Request):
    return templates.TemplateResponse("privacy.html", {"request": request})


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
