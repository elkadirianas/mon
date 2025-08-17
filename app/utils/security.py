from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.models.user import UserTable
from app.config import settings

def check_rate_limit(user: UserTable) -> bool:
    """Check if user has exceeded login attempt rate limit."""
    if user.failed_login_attempts >= settings.max_login_attempts:
        if user.locked_until and user.locked_until > datetime.utcnow():
            return False
    return True

def is_account_locked(user: UserTable) -> bool:
    """Check if user account is locked."""
    if user.locked_until and user.locked_until > datetime.utcnow():
        return True
    return False

def lock_account(db: Session, user: UserTable, duration_minutes: int = 30):
    """Lock user account for specified duration."""
    user.locked_until = datetime.utcnow() + timedelta(minutes=duration_minutes)
    user.failed_login_attempts = settings.max_login_attempts
    db.commit()

def reset_failed_attempts(db: Session, user: UserTable):
    """Reset failed login attempts counter."""
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login = datetime.utcnow()
    db.commit()

def increment_failed_attempts(db: Session, user: UserTable):
    """Increment failed login attempts."""
    user.failed_login_attempts += 1
    if user.failed_login_attempts >= settings.max_login_attempts:
        lock_account(db, user)
    db.commit()
