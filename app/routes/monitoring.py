from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_
from app.models.base import get_db
from app.models.monitoring import (
    InterfaceStatus, TransactionSummary, RealTimeMetrics, KPIDashboard,
    InterfaceStatusTable, TransactionSummaryTable, RealTimeMetricsTable
)
from app.utils.auth import get_current_active_user
from app.models.user import UserTable

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])

@router.get("/interfaces/status", response_model=List[InterfaceStatus])
async def get_interfaces_status(
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get current status of all payment interfaces."""
    
    interfaces = db.query(InterfaceStatusTable).all()
    
    # Calculate success rates
    result = []
    for interface in interfaces:
        success_rate = 0
        if interface.total_transactions_today > 0:
            success_rate = (interface.successful_transactions_today / interface.total_transactions_today) * 100
        
        interface_data = InterfaceStatus.from_orm(interface)
        interface_data.success_rate_today = success_rate
        result.append(interface_data)
    
    return result

@router.get("/interfaces/{interface_name}/kpis", response_model=KPIDashboard)
async def get_interface_kpis(
    interface_name: str,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get comprehensive KPIs for a specific interface."""
    
    # Get interface status
    interface_status = db.query(InterfaceStatusTable).filter(
        InterfaceStatusTable.interface_name == interface_name
    ).first()
    
    if not interface_status:
        raise HTTPException(status_code=404, detail="Interface not found")
    
    # Get latest real-time metrics
    latest_metrics = db.query(RealTimeMetricsTable).filter(
        RealTimeMetricsTable.interface_name == interface_name
    ).order_by(desc(RealTimeMetricsTable.metric_timestamp)).first()
    
    # Calculate rates
    total = interface_status.total_transactions_today
    success_rate = (interface_status.successful_transactions_today / total * 100) if total > 0 else 0
    rejection_rate_technical = (interface_status.rejected_technical_today / total * 100) if total > 0 else 0
    rejection_rate_functional = (interface_status.rejected_functional_today / total * 100) if total > 0 else 0
    
    return KPIDashboard(
        interface_name=interface_name,
        status=interface_status.status,
        total_transactions=total,
        successful_transactions=interface_status.successful_transactions_today,
        rejected_technical=interface_status.rejected_technical_today,
        rejected_functional=interface_status.rejected_functional_today,
        success_rate=success_rate,
        rejection_rate_technical=rejection_rate_technical,
        rejection_rate_functional=rejection_rate_functional,
        avg_processing_time_ms=float(interface_status.avg_processing_time_ms or 0),
        last_transaction_time=interface_status.last_transaction_time,
        transactions_5min=latest_metrics.transactions_last_5min if latest_metrics else 0,
        transactions_30min=latest_metrics.transactions_last_30min if latest_metrics else 0,
        transactions_hour=latest_metrics.transactions_last_hour if latest_metrics else 0
    )

@router.get("/interfaces/{interface_name}/realtime", response_model=List[RealTimeMetrics])
async def get_realtime_metrics(
    interface_name: str,
    hours: int = Query(default=1, ge=1, le=24),
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get real-time metrics for the last N hours."""
    
    cutoff_time = datetime.utcnow() - timedelta(hours=hours)
    
    metrics = db.query(RealTimeMetricsTable).filter(
        RealTimeMetricsTable.interface_name == interface_name,
        RealTimeMetricsTable.metric_timestamp >= cutoff_time
    ).order_by(RealTimeMetricsTable.metric_timestamp).all()
    
    return metrics

@router.get("/interfaces/{interface_name}/summaries", response_model=List[TransactionSummary])
async def get_transaction_summaries(
    interface_name: str,
    period: str = Query(default="5min", regex="^(5min|30min|1hour|daily)$"),
    days: int = Query(default=1, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get transaction summaries for a specific period."""
    
    cutoff_time = datetime.utcnow() - timedelta(days=days)
    
    summaries = db.query(TransactionSummaryTable).filter(
        TransactionSummaryTable.interface_name == interface_name,
        TransactionSummaryTable.summary_period == period,
        TransactionSummaryTable.period_start >= cutoff_time
    ).order_by(TransactionSummaryTable.period_start).all()
    
    # Calculate success rates
    result = []
    for summary in summaries:
        success_rate = 0
        if summary.total_transactions > 0:
            success_rate = (summary.successful_transactions / summary.total_transactions) * 100
        
        summary_data = TransactionSummary.from_orm(summary)
        summary_data.success_rate = success_rate
        result.append(summary_data)
    
    return result

@router.get("/dashboard/overview")
async def get_dashboard_overview(
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_active_user)
):
    """Get overview data for the main dashboard."""
    
    interfaces = db.query(InterfaceStatusTable).all()
    
    total_transactions = sum(i.total_transactions_today for i in interfaces)
    total_successful = sum(i.successful_transactions_today for i in interfaces)
    total_rejected_technical = sum(i.rejected_technical_today for i in interfaces)
    total_rejected_functional = sum(i.rejected_functional_today for i in interfaces)
    
    overall_success_rate = (total_successful / total_transactions * 100) if total_transactions > 0 else 0
    
    # Count interfaces by status
    status_counts = {}
    for interface in interfaces:
        status = interface.status
        status_counts[status] = status_counts.get(status, 0) + 1
    
    return {
        "total_interfaces": len(interfaces),
        "interfaces_online": status_counts.get('ONLINE', 0),
        "interfaces_degraded": status_counts.get('DEGRADED', 0),
        "interfaces_offline": status_counts.get('OFFLINE', 0),
        "total_transactions_today": total_transactions,
        "successful_transactions_today": total_successful,
        "rejected_technical_today": total_rejected_technical,
        "rejected_functional_today": total_rejected_functional,
        "overall_success_rate": overall_success_rate,
        "last_updated": max((i.updated_at for i in interfaces), default=datetime.utcnow())
    }
