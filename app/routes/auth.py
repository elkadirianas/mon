from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from app.models.base import get_db
from app.models.auth import Token, LoginRequest, ChangePasswordRequest
from app.models.user import User, UserCreate, UserTable
from app.utils.auth import (
    authenticate_user, create_access_token, get_password_hash,
    get_current_active_user
)
from app.utils.audit import log_user_action
from app.utils.security import (
    check_rate_limit, is_account_locked, reset_failed_attempts,
    increment_failed_attempts
)
from app.config import settings

router = APIRouter(prefix="/auth", tags=["authentication"])
security = HTTPBearer()

@router.post("/login", response_model=Token)
async def login(
    login_data: LoginRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Authenticate user and return JWT token."""
    
    # Get user
    user = db.query(UserTable).filter(UserTable.username == login_data.username).first()
    
    if not user:
        # Log failed attempt
        log_user_action(
            db, username=login_data.username, action="LOGIN_FAILED",
            resource="auth", request=request, success=False,
            details="User not found"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    # Check if account is locked
    if is_account_locked(user):
        log_user_action(
            db, user_id=user.id, username=user.username, action="LOGIN_BLOCKED",
            resource="auth", request=request, success=False,
            details="Account locked due to failed attempts"
        )
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account is locked due to too many failed login attempts"
        )
    
    # Check rate limit
    if not check_rate_limit(user):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later."
        )
    
    # Authenticate user
    authenticated_user = authenticate_user(db, login_data.username, login_data.password)
    
    if not authenticated_user:
        # Increment failed attempts
        increment_failed_attempts(db, user)
        log_user_action(
            db, user_id=user.id, username=user.username, action="LOGIN_FAILED",
            resource="auth", request=request, success=False,
            details="Invalid password"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    # Check if user is active
    if not authenticated_user.is_active:
        log_user_action(
            db, user_id=authenticated_user.id, username=authenticated_user.username,
            action="LOGIN_FAILED", resource="auth", request=request, success=False,
            details="Inactive user account"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    
    # Reset failed attempts on successful login
    reset_failed_attempts(db, authenticated_user)
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = create_access_token(
        data={"sub": authenticated_user.username},
        expires_delta=access_token_expires
    )
    
    # Log successful login
    log_user_action(
        db, user_id=authenticated_user.id, username=authenticated_user.username,
        action="LOGIN_SUCCESS", resource="auth", request=request, success=True
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": {
            "id": authenticated_user.id,
            "username": authenticated_user.username,
            "email": authenticated_user.email,
            "full_name": authenticated_user.full_name,
            "is_admin": authenticated_user.is_admin
        }
    }

@router.post("/register", response_model=User)
async def register(
    user_data: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Register a new user (admin only)."""
    
    # Check if current user is admin
    if not current_user.is_admin:
        log_user_action(
            db, user_id=current_user.id, username=current_user.username,
            action="REGISTER_DENIED", resource="users", request=request, success=False,
            details="Non-admin user attempted to register new user"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can register new users"
        )
    
    # Check if username already exists
    if db.query(UserTable).filter(UserTable.username == user_data.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    # Check if email already exists
    if db.query(UserTable).filter(UserTable.email == user_data.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(user_data.password)
    db_user = UserTable(
        username=user_data.username,
        email=user_data.email,
        full_name=user_data.full_name,
        hashed_password=hashed_password,
        is_active=user_data.is_active
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Log user creation
    log_user_action(
        db, user_id=current_user.id, username=current_user.username,
        action="USER_CREATED", resource="users", request=request, success=True,
        details=f"Created user: {user_data.username}"
    )
    
    return db_user

@router.post("/change-password")
async def change_password(
    password_data: ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Change user password."""
    
    # Verify current password
    authenticated_user = authenticate_user(db, current_user.username, password_data.current_password)
    if not authenticated_user:
        log_user_action(
            db, user_id=current_user.id, username=current_user.username,
            action="PASSWORD_CHANGE_FAILED", resource="auth", request=request, success=False,
            details="Invalid current password"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid current password"
        )
    
    # Update password
    current_user.hashed_password = get_password_hash(password_data.new_password)
    db.commit()
    
    # Log password change
    log_user_action(
        db, user_id=current_user.id, username=current_user.username,
        action="PASSWORD_CHANGED", resource="auth", request=request, success=True
    )
    
    return {"message": "Password changed successfully"}

@router.get("/me", response_model=User)
async def get_current_user_info(
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get current user information."""
    return current_user

@router.post("/logout")
async def logout(
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Logout user (for audit logging)."""
    
    # Log logout
    log_user_action(
        db, user_id=current_user.id, username=current_user.username,
        action="LOGOUT", resource="auth", request=request, success=True
    )
    
    return {"message": "Logged out successfully"}
