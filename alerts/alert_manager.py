import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.models.base import get_db, get_oracle_db
from app.models.user import AuditLogTable
from app.config import settings
from .notify import NotificationService

logger = logging.getLogger(__name__)

class AlertManager:
    """Manages alert checking and triggering."""
    
    def __init__(self):
        self.notification_service = NotificationService()
        self.oracle_schemas = {
            'ATM': 'atm_data',
            'VISA': 'visa_data',
            'MDS': 'mds_data',
            'CIS': 'cis_data'
        }
    
    def check_all_alerts(self):
        """Check all active alerts and trigger notifications if needed."""
        logger.info("Starting alert checking process")
        
        try:
            with next(get_db()) as app_db:
                # Get all active alerts
                alerts = app_db.execute(text("""
                    SELECT id, name, description, query_sql, threshold_value, 
                           threshold_operator, recipients, message, created_by
                    FROM alerts 
                    WHERE is_active = true
                """)).fetchall()
                
                for alert in alerts:
                    self._check_single_alert(alert, app_db)
                
                logger.info(f"Alert checking completed. Processed {len(alerts)} alerts")
                
        except Exception as e:
            logger.error(f"Alert checking failed: {str(e)}")
            raise
    
    def _check_single_alert(self, alert, app_db: Session):
        """Check a single alert and trigger if threshold is exceeded."""
        try:
            # Execute the alert query
            with next(get_oracle_db()) as oracle_db:
                result = oracle_db.execute(text(alert.query_sql)).fetchone()
                
                if not result:
                    logger.warning(f"Alert {alert.name} returned no results")
                    return
                
                # Get the first column value as the metric value
                metric_value = float(list(result)[0]) if result else 0
                
                # Check threshold
                threshold_exceeded = self._evaluate_threshold(
                    metric_value, alert.threshold_value, alert.threshold_operator
                )
                
                # Log the alert check
                self._log_alert_check(
                    app_db, alert.id, metric_value, threshold_exceeded
                )
                
                # Send notification if threshold exceeded
                if threshold_exceeded:
                    self._trigger_alert_notification(alert, metric_value)
                    logger.info(f"Alert {alert.name} triggered: {metric_value} {alert.threshold_operator} {alert.threshold_value}")
                
        except Exception as e:
            logger.error(f"Failed to check alert {alert.name}: {str(e)}")
            # Log failed alert check
            self._log_alert_check(
                app_db, alert.id, None, False, f"Error: {str(e)}"
            )
    
    def _evaluate_threshold(self, value: float, threshold: float, operator: str) -> bool:
        """Evaluate if threshold condition is met."""
        operators = {
            '>': lambda x, y: x > y,
            '<': lambda x, y: x < y,
            '>=': lambda x, y: x >= y,
            '<=': lambda x, y: x <= y,
            '==': lambda x, y: x == y,
            '!=': lambda x, y: x != y
        }
        
        if operator not in operators:
            logger.error(f"Invalid threshold operator: {operator}")
            return False
        
        return operators[operator](value, threshold)
    
    def _log_alert_check(self, db: Session, alert_id: int, value: Optional[float], 
                        triggered: bool, message: str = None):
        """Log alert check result."""
        try:
            log_entry = text("""
                INSERT INTO alert_logs (alert_id, checked_at, value_found, threshold_exceeded, alert_sent, message)
                VALUES (:alert_id, :checked_at, :value_found, :threshold_exceeded, :alert_sent, :message)
            """)
            
            db.execute(log_entry, {
                'alert_id': alert_id,
                'checked_at': datetime.utcnow(),
                'value_found': value,
                'threshold_exceeded': triggered,
                'alert_sent': triggered,
                'message': message
            })
            db.commit()
            
        except Exception as e:
            logger.error(f"Failed to log alert check: {str(e)}")
    
    def _trigger_alert_notification(self, alert, metric_value: float):
        """Trigger alert notification."""
        try:
            # Prepare alert message
            subject = f"ALERT: {alert.name}"
            
            message = f"""
            Alert: {alert.name}
            Description: {alert.description or 'No description provided'}
            
            Current Value: {metric_value}
            Threshold: {alert.threshold_operator} {alert.threshold_value}
            
            Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}
            
            {alert.message or 'No additional message provided'}
            
            ---
            Monetique Monitoring System
            """
            
            # Send notification
            recipients = alert.recipients if isinstance(alert.recipients, list) else [alert.recipients]
            
            for recipient in recipients:
                if recipient and '@' in recipient:
                    self.notification_service.send_email(
                        to_email=recipient,
                        subject=subject,
                        message=message
                    )
            
            logger.info(f"Alert notification sent for {alert.name} to {len(recipients)} recipients")
            
        except Exception as e:
            logger.error(f"Failed to send alert notification: {str(e)}")
    
    def create_alert(self, db: Session, alert_data: Dict[str, Any], created_by: int) -> int:
        """Create a new alert."""
        try:
            # Validate SQL query
            self._validate_alert_query(alert_data['query_sql'])
            
            # Insert alert
            insert_query = text("""
                INSERT INTO alerts (name, description, query_sql, threshold_value, 
                                  threshold_operator, check_frequency, recipients, 
                                  message, is_active, created_by, created_at)
                VALUES (:name, :description, :query_sql, :threshold_value,
                        :threshold_operator, :check_frequency, :recipients,
                        :message, :is_active, :created_by, :created_at)
                RETURNING id
            """)
            
            result = db.execute(insert_query, {
                'name': alert_data['name'],
                'description': alert_data.get('description'),
                'query_sql': alert_data['query_sql'],
                'threshold_value': alert_data['threshold_value'],
                'threshold_operator': alert_data['threshold_operator'],
                'check_frequency': alert_data.get('check_frequency', 300),  # 5 minutes default
                'recipients': alert_data['recipients'],
                'message': alert_data.get('message'),
                'is_active': alert_data.get('is_active', True),
                'created_by': created_by,
                'created_at': datetime.utcnow()
            })
            
            alert_id = result.fetchone()[0]
            db.commit()
            
            logger.info(f"Created alert {alert_data['name']} with ID {alert_id}")
            return alert_id
            
        except Exception as e:
            logger.error(f"Failed to create alert: {str(e)}")
            db.rollback()
            raise
    
    def _validate_alert_query(self, query: str):
        """Validate alert SQL query."""
        # Basic validation - ensure it's a SELECT query
        query_lower = query.lower().strip()
        
        if not query_lower.startswith('select'):
            raise ValueError("Alert query must be a SELECT statement")
        
        # Check for dangerous keywords
        dangerous_keywords = ['drop', 'delete', 'update', 'insert', 'create', 'alter', 'truncate']
        for keyword in dangerous_keywords:
            if keyword in query_lower:
                raise ValueError(f"Alert query cannot contain '{keyword}' statement")
        
        # Test query execution
        try:
            with next(get_oracle_db()) as oracle_db:
                result = oracle_db.execute(text(f"SELECT COUNT(*) FROM ({query}) subquery")).fetchone()
                if not result:
                    raise ValueError("Query returned no results")
        except Exception as e:
            raise ValueError(f"Invalid query: {str(e)}")
    
    def get_active_alerts(self, db: Session) -> List[Dict[str, Any]]:
        """Get all active alerts."""
        try:
            alerts = db.execute(text("""
                SELECT a.*, u.username as created_by_username,
                       (SELECT COUNT(*) FROM alert_logs al WHERE al.alert_id = a.id AND al.threshold_exceeded = true 
                        AND al.checked_at >= NOW() - INTERVAL '24 hours') as triggers_last_24h,
                       (SELECT MAX(al.checked_at) FROM alert_logs al WHERE al.alert_id = a.id) as last_checked
                FROM alerts a
                LEFT JOIN users u ON a.created_by = u.id
                WHERE a.is_active = true
                ORDER BY a.created_at DESC
            """)).fetchall()
            
            return [dict(alert) for alert in alerts]
            
        except Exception as e:
            logger.error(f"Failed to get active alerts: {str(e)}")
            return []
    
    def get_alert_history(self, db: Session, alert_id: int, days: int = 7) -> List[Dict[str, Any]]:
        """Get alert check history."""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            history = db.execute(text("""
                SELECT * FROM alert_logs
                WHERE alert_id = :alert_id AND checked_at >= :cutoff_date
                ORDER BY checked_at DESC
            """), {
                'alert_id': alert_id,
                'cutoff_date': cutoff_date
            }).fetchall()
            
            return [dict(record) for record in history]
            
        except Exception as e:
            logger.error(f"Failed to get alert history: {str(e)}")
            return []
