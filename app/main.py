from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
import logging
import structlog
from contextlib import asynccontextmanager
from sqlalchemy import create_engine
from app.config import settings
from app.models.base import Base, engine
from app.routes import auth_router, users_router, monitoring_router, alerts_router, reports_router
from app.models.user import UserTable
from app.utils.auth import get_password_hash
from etl.scheduler import ETLScheduler
from app.middleware.security import (
    SecurityHeadersMiddleware,
    RequestLoggingMiddleware,
    RateLimitMiddleware,
    DataMaskingMiddleware
)

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

# Global ETL scheduler instance
etl_scheduler = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting Monetique Monitoring API")
    
    # Create database tables
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created")
    
    # Create default admin user if not exists
    from sqlalchemy.orm import Session
    from app.models.base import SessionLocal
    
    db = SessionLocal()
    try:
        admin_user = db.query(UserTable).filter(UserTable.username == "admin").first()
        if not admin_user:
            admin_user = UserTable(
                username="admin",
                email="admin@monetique.local",
                full_name="System Administrator",
                hashed_password=get_password_hash("admin123"),
                is_admin=True,
                is_active=True
            )
            db.add(admin_user)
            db.commit()
            logger.info("Default admin user created")
    finally:
        db.close()
    
    global etl_scheduler
    etl_scheduler = ETLScheduler()
    etl_scheduler.start()
    logger.info("ETL scheduler started")
    
    yield
    
    # Shutdown
    if etl_scheduler:
        etl_scheduler.stop()
        logger.info("ETL scheduler stopped")
    
    logger.info("Shutting down Monetique Monitoring API")

# Create FastAPI application
app = FastAPI(
    title="Monetique Monitoring API",
    description="Payment Systems Monitoring Dashboard API with PCI DSS compliance",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware, calls=100, period=60)
app.add_middleware(DataMaskingMiddleware)

# Security middleware
if settings.environment == "production":
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*.monetique.local", "localhost"]
    )

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8050", "http://localhost:3000"] if settings.environment == "development" else [],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(monitoring_router)
app.include_router(alerts_router)
app.include_router(reports_router)

# Global exception handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.error(
        "HTTP Exception",
        status_code=exc.status_code,
        detail=exc.detail,
        path=request.url.path,
        method=request.method
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled Exception",
        error=str(exc),
        path=request.url.path,
        method=request.method
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

# Health check endpoint
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "environment": settings.environment,
        "version": "1.0.0"
    }

# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "Monetique Monitoring API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

# ETL status endpoint
@app.get("/api/etl/status")
async def get_etl_status(current_user: UserTable = Depends(get_current_active_user)):
    """Get ETL scheduler status (admin only)."""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    if etl_scheduler:
        return {
            "scheduler_running": etl_scheduler.scheduler.running,
            "jobs": etl_scheduler.get_job_status()
        }
    
    return {"scheduler_running": False, "jobs": []}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.environment == "development",
        log_level=settings.log_level.lower()
    )
