from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://app_user:app_pass@localhost:5432/monetique_app"
    oracle_url: str = "postgresql://oracle_user:oracle_pass@localhost:5433/oracle_sim"
    
    # Security
    secret_key: str = "your-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Environment
    environment: str = "development"
    
    # Redis
    redis_url: str = "redis://localhost:6379"
    
    # Email Configuration
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    
    # Monitoring
    data_collection_interval: int = 60
    alert_check_interval: int = 300
    report_generation_hour: int = 8
    
    # PCI DSS Compliance
    enable_audit_logs: bool = True
    log_level: str = "INFO"
    max_login_attempts: int = 3
    session_timeout: int = 1800
    
    class Config:
        env_file = ".env"

settings = Settings()
