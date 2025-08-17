from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import Request
from app.models.user import AuditLogTable
from app.models.base import get_db
import logging

logger = logging.getLogger(__name__)

def log_user_action(
    db: Session,
    user_id: int = None,
    username: str = None,
    action: str = "",
    resource: str = None,
    request: Request = None,
    success: bool = True,
    details: str = None
):
    """Log user action for audit trail."""
    try:
        audit_log = AuditLogTable(
            user_id=user_id,
            username=username,
            action=action,
            resource=resource,
            ip_address=request.client.host if request else None,
            user_agent=request.headers.get("user-agent") if request else None,
            success=success,
            details=details,
            timestamp=datetime.utcnow()
        )
        
        db.add(audit_log)
        db.commit()
        
        logger.info(f"Audit log created: {action} by {username} - Success: {success}")
        
    except Exception as e:
        logger.error(f"Failed to create audit log: {str(e)}")
        db.rollback()
