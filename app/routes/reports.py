from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from datetime import time
from app.models.base import get_db
from app.utils.auth import get_current_active_user
from app.models.user import UserTable
from app.utils.audit import log_user_action
from app.services.report_service import ReportService

router = APIRouter(prefix="/api/reports", tags=["reports"])

class ReportCreate(BaseModel):
    name: str
    subject: str = None
    description: str = None
    query_sql: str
    frequency: str = "daily"  # daily, weekly, monthly
    schedule_time: time = None
    recipients: List[EmailStr]
    message: str = None
    is_active: bool = True

@router.get("/")
async def get_reports(
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get all reports."""
    
    from sqlalchemy import text
    
    reports = db.execute(text("""
        SELECT r.*, u.username as created_by_username,
               (SELECT COUNT(*) FROM report_logs rl WHERE rl.report_id = r.id) as execution_count,
               (SELECT MAX(rl.executed_at) FROM report_logs rl WHERE rl.report_id = r.id) as last_executed
        FROM reports r
        LEFT JOIN users u ON r.created_by = u.id
        WHERE r.is_active = true
        ORDER BY r.created_at DESC
    """)).fetchall()
    
    return {"reports": [dict(report) for report in reports]}

@router.post("/")
async def create_report(
    report_data: ReportCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Create a new report."""
    
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can create reports"
        )
    
    try:
        report_service = ReportService()
        report_id = report_service.create_report(
            db, report_data.dict(), current_user.id
        )
        
        # Log report creation
        log_user_action(
            db, user_id=current_user.id, username=current_user.username,
            action="REPORT_CREATED", resource="reports", request=request, success=True,
            details=f"Created report: {report_data.name}"
        )
        
        return {"message": "Report created successfully", "report_id": report_id}
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to create report")

@router.post("/{report_id}/generate")
async def generate_report(
    report_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Generate and send a report manually."""
    
    try:
        report_service = ReportService()
        success = report_service.generate_and_send_report(report_id, db)
        
        if success:
            # Log report generation
            log_user_action(
                db, user_id=current_user.id, username=current_user.username,
                action="REPORT_GENERATED", resource="reports", request=request, success=True,
                details=f"Generated report ID: {report_id}"
            )
            
            return {"message": "Report generated and sent successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to generate report")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to generate report")

@router.get("/{report_id}/history")
async def get_report_history(
    report_id: int,
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get report execution history."""
    
    report_service = ReportService()
    history = report_service.get_report_history(db, report_id, days)
    
    return {"history": history}

@router.delete("/{report_id}")
async def delete_report(
    report_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Delete a report (admin only)."""
    
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can delete reports"
        )
    
    try:
        from sqlalchemy import text
        
        # Deactivate report instead of deleting
        db.execute(text("""
            UPDATE reports SET is_active = false, updated_at = NOW()
            WHERE id = :report_id
        """), {'report_id': report_id})
        db.commit()
        
        # Log report deletion
        log_user_action(
            db, user_id=current_user.id, username=current_user.username,
            action="REPORT_DELETED", resource="reports", request=request, success=True,
            details=f"Deactivated report ID: {report_id}"
        )
        
        return {"message": "Report deleted successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to delete report")
