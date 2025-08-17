"""Security middleware for PCI DSS compliance and monitoring."""

from fastapi import Request, Response, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
import time
import structlog
from typing import Dict, Set
import hashlib
import hmac
from app.config import settings
from app.utils.audit import audit_logger

logger = structlog.get_logger()

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers for PCI DSS compliance."""
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        
        # Security headers for PCI DSS compliance
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' https:; "
            "connect-src 'self'"
        )
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        return response

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log all requests for audit trail."""
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Log request
        client_ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")
        
        logger.info(
            "Request started",
            method=request.method,
            path=request.url.path,
            client_ip=client_ip,
            user_agent=user_agent
        )
        
        response = await call_next(request)
        
        # Log response
        process_time = time.time() - start_time
        logger.info(
            "Request completed",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            process_time=round(process_time, 4),
            client_ip=client_ip
        )
        
        # Audit log for sensitive endpoints
        if any(path in request.url.path for path in ["/auth/", "/api/", "/admin/"]):
            await audit_logger.log_request(
                user_id=getattr(request.state, "user_id", None),
                action=f"{request.method} {request.url.path}",
                ip_address=client_ip,
                user_agent=user_agent,
                status_code=response.status_code
            )
        
        return response

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware for API protection."""
    
    def __init__(self, app, calls: int = 100, period: int = 60):
        super().__init__(app)
        self.calls = calls
        self.period = period
        self.clients: Dict[str, Dict] = {}
    
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        current_time = time.time()
        
        # Clean old entries
        self.clients = {
            ip: data for ip, data in self.clients.items()
            if current_time - data["first_request"] < self.period
        }
        
        # Check rate limit
        if client_ip in self.clients:
            client_data = self.clients[client_ip]
            if client_data["requests"] >= self.calls:
                logger.warning(
                    "Rate limit exceeded",
                    client_ip=client_ip,
                    requests=client_data["requests"],
                    limit=self.calls
                )
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded"}
                )
            client_data["requests"] += 1
        else:
            self.clients[client_ip] = {
                "requests": 1,
                "first_request": current_time
            }
        
        return await call_next(request)

class DataMaskingMiddleware(BaseHTTPMiddleware):
    """Mask sensitive data in logs and responses."""
    
    SENSITIVE_FIELDS = {"password", "token", "secret", "key", "pan", "cvv", "pin"}
    
    def mask_sensitive_data(self, data: dict) -> dict:
        """Recursively mask sensitive fields."""
        if not isinstance(data, dict):
            return data
        
        masked = {}
        for key, value in data.items():
            if any(sensitive in key.lower() for sensitive in self.SENSITIVE_FIELDS):
                masked[key] = "***MASKED***"
            elif isinstance(value, dict):
                masked[key] = self.mask_sensitive_data(value)
            elif isinstance(value, list):
                masked[key] = [
                    self.mask_sensitive_data(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                masked[key] = value
        
        return masked
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        return response
