from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from app.models.base import get_db
from app.utils.auth import get_current_active_user
from app.models.user import UserTable
from app.utils.audit import log_user_action
from alerts.alert_manager import AlertManager

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

class AlertCreate(BaseModel):
    name: str
    description: str = None
    query_sql: str
    threshold_value: float
    threshold_operator: str  # >, <, >=, <=, ==, !=
    check_frequency: int = 300  # seconds
    recipients: List[EmailStr]
    message: str = None
    is_active: bool = True

class AlertUpdate(BaseModel):
    name: str = None
    description: str = None
    query_sql: str = None
    threshold_value: float = None
    threshold_operator: str = None
    check_frequency: int = None
    recipients: List[EmailStr] = None
    message: str = None
    is_active: bool = None

@router.get("/")
async def get_alerts(
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get all active alerts."""
    
    alert_manager = AlertManager()
    alerts = alert_manager.get_active_alerts(db)
    
    return {"alerts": alerts}

@router.post("/")
async def create_alert(
    alert_data: AlertCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Create a new alert."""
    
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can create alerts"
        )
    
    try:
        alert_manager = AlertManager()
        alert_id = alert_manager.create_alert(
            db, alert_data.dict(), current_user.id
        )
        
        # Log alert creation
        log_user_action(
            db, user_id=current_user.id, username=current_user.username,
            action="ALERT_CREATED", resource="alerts", request=request, success=True,
            details=f"Created alert: {alert_data.name}"
        )
        
        return {"message": "Alert created successfully", "alert_id": alert_id}
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to create alert")

@router.get("/{alert_id}/history")
async def get_alert_history(
    alert_id: int,
    days: int = 7,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get alert check history."""
    
    alert_manager = AlertManager()
    history = alert_manager.get_alert_history(db, alert_id, days)
    
    return {"history": history}

@router.post("/check")
async def trigger_alert_check(
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Manually trigger alert checking (admin only)."""
    
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can trigger alert checks"
        )
    
    try:
        alert_manager = AlertManager()
        alert_manager.check_all_alerts()
        
        # Log manual alert check
        log_user_action(
            db, user_id=current_user.id, username=current_user.username,
            action="ALERT_CHECK_TRIGGERED", resource="alerts", request=request, success=True
        )
        
        return {"message": "Alert check completed successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to check alerts")

@router.delete("/{alert_id}")
async def delete_alert(
    alert_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Delete an alert (admin only)."""
    
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can delete alerts"
        )
    
    try:
        from sqlalchemy import text
        
        # Deactivate alert instead of deleting
        db.execute(text("""
            UPDATE alerts SET is_active = false, updated_at = NOW()
            WHERE id = :alert_id
        """), {'alert_id': alert_id})
        db.commit()
        
        # Log alert deletion
        log_user_action(
            db, user_id=current_user.id, username=current_user.username,
            action="ALERT_DELETED", resource="alerts", request=request, success=True,
            details=f"Deactivated alert ID: {alert_id}"
        )
        
        return {"message": "Alert deleted successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to delete alert")
