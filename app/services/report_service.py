import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text
import os
from pathlib import Path
from app.models.base import get_db, get_oracle_db
from app.config import settings
from alerts.notify import NotificationService

logger = logging.getLogger(__name__)

class ReportService:
    """Service for generating and managing reports."""
    
    def __init__(self):
        self.notification_service = NotificationService()
        self.reports_dir = Path("reports")
        self.reports_dir.mkdir(exist_ok=True)
        
        self.oracle_schemas = {
            'ATM': 'atm_data',
            'VISA': 'visa_data',
            'MDS': 'mds_data',
            'CIS': 'cis_data'
        }
    
    def generate_report(self, report_id: int, db: Session) -> Optional[str]:
        """Generate a report and return the file path."""
        try:
            # Get report configuration
            report = db.execute(text("""
                SELECT * FROM reports WHERE id = :report_id AND is_active = true
            """), {'report_id': report_id}).fetchone()
            
            if not report:
                logger.error(f"Report {report_id} not found or inactive")
                return None
            
            # Execute report query
            with next(get_oracle_db()) as oracle_db:
                result = oracle_db.execute(text(report.query_sql)).fetchall()
                
                if not result:
                    logger.warning(f"Report {report.name} returned no data")
                    return None
                
                # Convert to DataFrame
                df = pd.DataFrame(result)
                
                # Generate filename
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{report.name.replace(' ', '_')}_{timestamp}.xlsx"
                file_path = self.reports_dir / filename
                
                # Create Excel file
                with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                    df.to_excel(writer, sheet_name='Data', index=False)
                    
                    # Add metadata sheet
                    metadata = pd.DataFrame({
                        'Property': ['Report Name', 'Generated At', 'Total Records', 'Query'],
                        'Value': [
                            report.name,
                            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            len(df),
                            report.query_sql
                        ]
                    })
                    metadata.to_excel(writer, sheet_name='Metadata', index=False)
                
                # Log report generation
                self._log_report_execution(
                    db, report_id, 'success', str(file_path), len(df)
                )
                
                logger.info(f"Report {report.name} generated successfully: {file_path}")
                return str(file_path)
                
        except Exception as e:
            logger.error(f"Failed to generate report {report_id}: {str(e)}")
            self._log_report_execution(
                db, report_id, 'failed', None, 0, str(e)
            )
            return None
    
    def generate_and_send_report(self, report_id: int, db: Session) -> bool:
        """Generate report and send via email."""
        try:
            # Get report configuration
            report = db.execute(text("""
                SELECT * FROM reports WHERE id = :report_id AND is_active = true
            """), {'report_id': report_id}).fetchone()
            
            if not report:
                logger.error(f"Report {report_id} not found or inactive")
                return False
            
            # Generate report file
            file_path = self.generate_report(report_id, db)
            if not file_path:
                return False
            
            # Prepare email
            subject = report.subject or f"Report: {report.name}"
            
            message = f"""
Report: {report.name}
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

{report.message or 'Please find the attached report.'}

---
Monetique Monitoring System
            """
            
            html_content = self._create_report_email_html(report, file_path)
            
            # Send to recipients
            recipients = report.recipients if isinstance(report.recipients, list) else [report.recipients]
            
            success = False
            for recipient in recipients:
                if recipient and '@' in recipient:
                    if self.notification_service.send_email(
                        to_email=recipient,
                        subject=subject,
                        message=message,
                        attachments=[file_path],
                        html_content=html_content
                    ):
                        success = True
            
            if success:
                logger.info(f"Report {report.name} sent successfully to {len(recipients)} recipients")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to generate and send report {report_id}: {str(e)}")
            return False
    
    def _create_report_email_html(self, report, file_path: str) -> str:
        """Create HTML email content for report."""
        file_size = os.path.getsize(file_path) / 1024  # KB
        
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f8f9fa;">
            <div style="max-width: 600px; margin: 0 auto; background-color: white; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px 8px 0 0;">
                    <h1 style="margin: 0; font-size: 24px;">📊 Report Generated</h1>
                    <p style="margin: 5px 0 0 0; opacity: 0.9;">Monetique Monitoring System</p>
                </div>
                <div style="padding: 30px;">
                    <h2 style="color: #333; margin-top: 0;">{report.name}</h2>
                    <p style="color: #666;">{report.description or 'Automated report generation'}</p>
                    
                    <div style="background-color: #f8f9fa; padding: 20px; border-radius: 6px; margin: 20px 0;">
                        <p style="margin: 0;"><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                        <p style="margin: 10px 0 0 0;"><strong>File Size:</strong> {file_size:.1f} KB</p>
                        <p style="margin: 10px 0 0 0;"><strong>Format:</strong> Excel (.xlsx)</p>
                    </div>
                    
                    <p style="color: #666;">{report.message or 'Please find the attached report.'}</p>
                </div>
                <div style="background-color: #f8f9fa; padding: 15px; border-radius: 0 0 8px 8px; text-align: center; color: #6c757d; font-size: 12px;">
                    Monetique Monitoring Dashboard
                </div>
            </div>
        </body>
        </html>
        """
    
    def _log_report_execution(self, db: Session, report_id: int, status: str,
                             file_path: Optional[str], records_count: int, message: str = None):
        """Log report execution."""
        try:
            log_entry = text("""
                INSERT INTO report_logs (report_id, executed_at, status, file_path, message, records_count)
                VALUES (:report_id, :executed_at, :status, :file_path, :message, :records_count)
            """)
            
            db.execute(log_entry, {
                'report_id': report_id,
                'executed_at': datetime.utcnow(),
                'status': status,
                'file_path': file_path,
                'message': message,
                'records_count': records_count
            })
            db.commit()
            
        except Exception as e:
            logger.error(f"Failed to log report execution: {str(e)}")
    
    def create_report(self, db: Session, report_data: Dict[str, Any], created_by: int) -> int:
        """Create a new report."""
        try:
            # Validate SQL query
            self._validate_report_query(report_data['query_sql'])
            
            # Insert report
            insert_query = text("""
                INSERT INTO reports (name, subject, description, query_sql, frequency, 
                                   schedule_time, recipients, message, is_active, 
                                   created_by, created_at)
                VALUES (:name, :subject, :description, :query_sql, :frequency,
                        :schedule_time, :recipients, :message, :is_active,
                        :created_by, :created_at)
                RETURNING id
            """)
            
            result = db.execute(insert_query, {
                'name': report_data['name'],
                'subject': report_data.get('subject'),
                'description': report_data.get('description'),
                'query_sql': report_data['query_sql'],
                'frequency': report_data.get('frequency', 'daily'),
                'schedule_time': report_data.get('schedule_time'),
                'recipients': report_data['recipients'],
                'message': report_data.get('message'),
                'is_active': report_data.get('is_active', True),
                'created_by': created_by,
                'created_at': datetime.utcnow()
            })
            
            report_id = result.fetchone()[0]
            db.commit()
            
            logger.info(f"Created report {report_data['name']} with ID {report_id}")
            return report_id
            
        except Exception as e:
            logger.error(f"Failed to create report: {str(e)}")
            db.rollback()
            raise
    
    def _validate_report_query(self, query: str):
        """Validate report SQL query."""
        # Basic validation - ensure it's a SELECT query
        query_lower = query.lower().strip()
        
        if not query_lower.startswith('select'):
            raise ValueError("Report query must be a SELECT statement")
        
        # Check for dangerous keywords
        dangerous_keywords = ['drop', 'delete', 'update', 'insert', 'create', 'alter', 'truncate']
        for keyword in dangerous_keywords:
            if keyword in query_lower:
                raise ValueError(f"Report query cannot contain '{keyword}' statement")
        
        # Test query execution
        try:
            with next(get_oracle_db()) as oracle_db:
                result = oracle_db.execute(text(f"SELECT COUNT(*) FROM ({query}) subquery")).fetchone()
                if result is None:
                    raise ValueError("Query returned no results")
        except Exception as e:
            raise ValueError(f"Invalid query: {str(e)}")
    
    def get_scheduled_reports(self, db: Session) -> List[Dict[str, Any]]:
        """Get reports that need to be executed based on schedule."""
        try:
            current_time = datetime.now().time()
            current_day = datetime.now().strftime('%A').lower()
            
            # Get reports scheduled for current time (within 5 minutes)
            reports = db.execute(text("""
                SELECT r.*, u.username as created_by_username,
                       (SELECT MAX(rl.executed_at) FROM report_logs rl WHERE rl.report_id = r.id) as last_executed
                FROM reports r
                LEFT JOIN users u ON r.created_by = u.id
                WHERE r.is_active = true
                  AND r.schedule_time IS NOT NULL
                  AND ABS(EXTRACT(EPOCH FROM (r.schedule_time - :current_time))) <= 300
            """), {
                'current_time': current_time
            }).fetchall()
            
            # Filter based on frequency
            scheduled_reports = []
            for report in reports:
                should_run = False
                
                if report.frequency == 'daily':
                    # Run daily if not run today
                    if not report.last_executed or report.last_executed.date() < datetime.now().date():
                        should_run = True
                elif report.frequency == 'weekly':
                    # Run weekly on specific day
                    if not report.last_executed or (datetime.now() - report.last_executed).days >= 7:
                        should_run = True
                elif report.frequency == 'monthly':
                    # Run monthly on specific day
                    if not report.last_executed or (datetime.now() - report.last_executed).days >= 30:
                        should_run = True
                
                if should_run:
                    scheduled_reports.append(dict(report))
            
            return scheduled_reports
            
        except Exception as e:
            logger.error(f"Failed to get scheduled reports: {str(e)}")
            return []
    
    def get_report_history(self, db: Session, report_id: int, days: int = 30) -> List[Dict[str, Any]]:
        """Get report execution history."""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            history = db.execute(text("""
                SELECT * FROM report_logs
                WHERE report_id = :report_id AND executed_at >= :cutoff_date
                ORDER BY executed_at DESC
            """), {
                'report_id': report_id,
                'cutoff_date': cutoff_date
            }).fetchall()
            
            return [dict(record) for record in history]
            
        except Exception as e:
            logger.error(f"Failed to get report history: {str(e)}")
            return []
