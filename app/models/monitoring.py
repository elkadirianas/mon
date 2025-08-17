from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, DECIMAL, ARRAY
from sqlalchemy.sql import func
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from .base import Base

# SQLAlchemy Models
class InterfaceStatusTable(Base):
    __tablename__ = "interface_status"
    
    id = Column(Integer, primary_key=True, index=True)
    interface_name = Column(String(50), nullable=False, index=True)
    status = Column(String(20), nullable=False)  # ONLINE, OFFLINE, DEGRADED
    last_transaction_time = Column(DateTime(timezone=True))
    total_transactions_today = Column(Integer, default=0)
    successful_transactions_today = Column(Integer, default=0)
    rejected_technical_today = Column(Integer, default=0)
    rejected_functional_today = Column(Integer, default=0)
    avg_processing_time_ms = Column(DECIMAL(10,2))
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class TransactionSummaryTable(Base):
    __tablename__ = "transaction_summaries"
    
    id = Column(Integer, primary_key=True, index=True)
    interface_name = Column(String(50), nullable=False, index=True)
    summary_period = Column(String(20), nullable=False)  # 5min, 30min, 1hour, daily
    period_start = Column(DateTime(timezone=True), nullable=False, index=True)
    period_end = Column(DateTime(timezone=True), nullable=False)
    total_transactions = Column(Integer, default=0)
    successful_transactions = Column(Integer, default=0)
    rejected_technical = Column(Integer, default=0)
    rejected_functional = Column(Integer, default=0)
    avg_processing_time_ms = Column(DECIMAL(10,2))
    min_processing_time_ms = Column(Integer)
    max_processing_time_ms = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class RealTimeMetricsTable(Base):
    __tablename__ = "realtime_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    interface_name = Column(String(50), nullable=False, index=True)
    metric_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    transactions_last_5min = Column(Integer, default=0)
    transactions_last_30min = Column(Integer, default=0)
    transactions_last_hour = Column(Integer, default=0)
    success_rate_5min = Column(DECIMAL(5,2))
    success_rate_30min = Column(DECIMAL(5,2))
    success_rate_hour = Column(DECIMAL(5,2))
    avg_response_time_5min = Column(DECIMAL(10,2))
    last_transaction_id = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# Pydantic Models for API
class InterfaceStatus(BaseModel):
    interface_name: str
    status: str
    last_transaction_time: Optional[datetime]
    total_transactions_today: int
    successful_transactions_today: int
    rejected_technical_today: int
    rejected_functional_today: int
    success_rate_today: Optional[float]
    avg_processing_time_ms: Optional[float]
    updated_at: datetime
    
    class Config:
        from_attributes = True

class TransactionSummary(BaseModel):
    interface_name: str
    summary_period: str
    period_start: datetime
    period_end: datetime
    total_transactions: int
    successful_transactions: int
    rejected_technical: int
    rejected_functional: int
    success_rate: Optional[float]
    avg_processing_time_ms: Optional[float]
    min_processing_time_ms: Optional[int]
    max_processing_time_ms: Optional[int]
    
    class Config:
        from_attributes = True

class RealTimeMetrics(BaseModel):
    interface_name: str
    metric_timestamp: datetime
    transactions_last_5min: int
    transactions_last_30min: int
    transactions_last_hour: int
    success_rate_5min: Optional[float]
    success_rate_30min: Optional[float]
    success_rate_hour: Optional[float]
    avg_response_time_5min: Optional[float]
    last_transaction_id: Optional[str]
    
    class Config:
        from_attributes = True

class KPIDashboard(BaseModel):
    interface_name: str
    status: str
    total_transactions: int
    successful_transactions: int
    rejected_technical: int
    rejected_functional: int
    success_rate: float
    rejection_rate_technical: float
    rejection_rate_functional: float
    avg_processing_time_ms: float
    last_transaction_time: Optional[datetime]
    transactions_5min: int
    transactions_30min: int
    transactions_hour: int
