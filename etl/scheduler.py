import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from .collector import DataCollector
from alerts.alert_manager import AlertManager
from app.services.report_service import ReportService
from app.models.base import get_db
from app.config import settings

logger = logging.getLogger(__name__)

class ETLScheduler:
    """Scheduler for ETL data collection tasks."""
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self.data_collector = DataCollector()
        self.alert_manager = AlertManager()
        self.report_service = ReportService()
        self._setup_jobs()
    
    def _setup_jobs(self):
        """Setup scheduled jobs for data collection."""
        
        # Main data collection job - every minute
        self.scheduler.add_job(
            func=self._collect_data_job,
            trigger=IntervalTrigger(seconds=settings.data_collection_interval),
            id='data_collection',
            name='Payment Interface Data Collection',
            replace_existing=True,
            max_instances=1
        )
        
        # Alert checking job - every 5 minutes
        self.scheduler.add_job(
            func=self._check_alerts_job,
            trigger=IntervalTrigger(seconds=settings.alert_check_interval),
            id='alert_checking',
            name='Alert Threshold Checking',
            replace_existing=True,
            max_instances=1
        )
        
        # Report generation job - every hour
        self.scheduler.add_job(
            func=self._generate_scheduled_reports_job,
            trigger=CronTrigger(minute=0),  # Every hour at minute 0
            id='report_generation',
            name='Scheduled Report Generation',
            replace_existing=True
        )
        
        # Cleanup old data job - daily at 2 AM
        self.scheduler.add_job(
            func=self._cleanup_old_data_job,
            trigger=CronTrigger(hour=2, minute=0),
            id='cleanup_old_data',
            name='Cleanup Old Monitoring Data',
            replace_existing=True
        )
        
        # Generate daily summaries - daily at 1 AM
        self.scheduler.add_job(
            func=self._generate_daily_summaries_job,
            trigger=CronTrigger(hour=1, minute=0),
            id='daily_summaries',
            name='Generate Daily Summaries',
            replace_existing=True
        )
        
        logger.info("ETL scheduler jobs configured")
    
    async def _collect_data_job(self):
        """Job function for data collection."""
        try:
            logger.info("Starting scheduled data collection")
            self.data_collector.collect_all_interfaces()
            logger.info("Scheduled data collection completed")
            
        except Exception as e:
            logger.error(f"Scheduled data collection failed: {str(e)}")
    
    async def _check_alerts_job(self):
        """Job function for alert checking."""
        try:
            logger.info("Starting scheduled alert checking")
            self.alert_manager.check_all_alerts()
            logger.info("Scheduled alert checking completed")
            
        except Exception as e:
            logger.error(f"Scheduled alert checking failed: {str(e)}")
    
    async def _generate_scheduled_reports_job(self):
        """Job function for generating scheduled reports."""
        try:
            logger.info("Starting scheduled report generation")
            
            with next(get_db()) as db:
                scheduled_reports = self.report_service.get_scheduled_reports(db)
                
                for report in scheduled_reports:
                    try:
                        success = self.report_service.generate_and_send_report(report['id'], db)
                        if success:
                            logger.info(f"Generated scheduled report: {report['name']}")
                        else:
                            logger.error(f"Failed to generate scheduled report: {report['name']}")
                    except Exception as e:
                        logger.error(f"Error generating report {report['name']}: {str(e)}")
                
                logger.info(f"Scheduled report generation completed. Processed {len(scheduled_reports)} reports")
            
        except Exception as e:
            logger.error(f"Scheduled report generation failed: {str(e)}")

    async def _cleanup_old_data_job(self):
        """Job function for cleaning up old data."""
        try:
            logger.info("Starting cleanup of old monitoring data")
            
            from app.models.base import get_db
            from app.models.monitoring import RealTimeMetricsTable, TransactionSummaryTable
            from datetime import timedelta
            
            # Keep real-time metrics for 7 days
            cutoff_realtime = datetime.utcnow() - timedelta(days=7)
            
            # Keep 5-minute summaries for 30 days, 30-minute summaries for 90 days
            cutoff_5min = datetime.utcnow() - timedelta(days=30)
            cutoff_30min = datetime.utcnow() - timedelta(days=90)
            
            with next(get_db()) as db:
                # Cleanup real-time metrics
                deleted_realtime = db.query(RealTimeMetricsTable).filter(
                    RealTimeMetricsTable.metric_timestamp < cutoff_realtime
                ).delete()
                
                # Cleanup 5-minute summaries
                deleted_5min = db.query(TransactionSummaryTable).filter(
                    TransactionSummaryTable.summary_period == '5min',
                    TransactionSummaryTable.period_start < cutoff_5min
                ).delete()
                
                # Cleanup 30-minute summaries
                deleted_30min = db.query(TransactionSummaryTable).filter(
                    TransactionSummaryTable.summary_period == '30min',
                    TransactionSummaryTable.period_start < cutoff_30min
                ).delete()
                
                db.commit()
                
                logger.info(f"Cleanup completed: {deleted_realtime} realtime metrics, "
                           f"{deleted_5min} 5min summaries, {deleted_30min} 30min summaries deleted")
                
        except Exception as e:
            logger.error(f"Data cleanup failed: {str(e)}")
    
    async def _generate_daily_summaries_job(self):
        """Job function for generating daily summaries."""
        try:
            logger.info("Starting daily summary generation")
            
            from app.models.base import get_db, get_oracle_db
            from app.models.monitoring import TransactionSummaryTable
            from datetime import timedelta
            from sqlalchemy import text
            
            yesterday = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
            today = yesterday + timedelta(days=1)
            
            with next(get_db()) as app_db, next(get_oracle_db()) as oracle_db:
                for interface in self.data_collector.interfaces:
                    schema = self.data_collector.oracle_schemas[interface]
                    
                    # Check if daily summary already exists
                    existing = app_db.query(TransactionSummaryTable).filter(
                        TransactionSummaryTable.interface_name == interface,
                        TransactionSummaryTable.summary_period == 'daily',
                        TransactionSummaryTable.period_start == yesterday
                    ).first()
                    
                    if existing:
                        continue
                    
                    # Generate daily summary
                    query = text(f"""
                        SELECT 
                            COUNT(*) as total_transactions,
                            COUNT(CASE WHEN status = 'SUCCESS' THEN 1 END) as successful_transactions,
                            COUNT(CASE WHEN status = 'REJECTED_TECHNICAL' THEN 1 END) as rejected_technical,
                            COUNT(CASE WHEN status = 'REJECTED_FUNCTIONAL' THEN 1 END) as rejected_functional,
                            AVG(processing_time_ms) as avg_processing_time,
                            MIN(processing_time_ms) as min_processing_time,
                            MAX(processing_time_ms) as max_processing_time
                        FROM {schema}.transactions
                        WHERE transaction_time >= :start_time AND transaction_time < :end_time
                    """)
                    
                    result = oracle_db.execute(query, {
                        'start_time': yesterday,
                        'end_time': today
                    }).fetchone()
                    
                    if result and result.total_transactions > 0:
                        summary = TransactionSummaryTable(
                            interface_name=interface,
                            summary_period='daily',
                            period_start=yesterday,
                            period_end=today,
                            total_transactions=result.total_transactions,
                            successful_transactions=result.successful_transactions,
                            rejected_technical=result.rejected_technical,
                            rejected_functional=result.rejected_functional,
                            avg_processing_time_ms=float(result.avg_processing_time) if result.avg_processing_time else 0,
                            min_processing_time_ms=result.min_processing_time,
                            max_processing_time_ms=result.max_processing_time
                        )
                        
                        app_db.add(summary)
                        logger.info(f"Generated daily summary for {interface}")
                
                app_db.commit()
                
            logger.info("Daily summary generation completed")
            
        except Exception as e:
            logger.error(f"Daily summary generation failed: {str(e)}")
    
    def start(self):
        """Start the scheduler."""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("ETL scheduler started")
    
    def stop(self):
        """Stop the scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("ETL scheduler stopped")
    
    def get_job_status(self):
        """Get status of all scheduled jobs."""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                'id': job.id,
                'name': job.name,
                'next_run': job.next_run_time,
                'trigger': str(job.trigger)
            })
        return jobs
