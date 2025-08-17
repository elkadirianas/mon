import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import text, func
import pandas as pd
import random
from app.models.base import get_db, get_oracle_db
from app.models.monitoring import (
    InterfaceStatusTable, TransactionSummaryTable, RealTimeMetricsTable
)
from app.config import settings

logger = logging.getLogger(__name__)

class DataCollector:
    """ETL Data Collector for payment interface monitoring."""
    
    def __init__(self):
        self.interfaces = ['ATM', 'VISA', 'MDS', 'CIS']
        self.oracle_schemas = {
            'ATM': 'atm_data',
            'VISA': 'visa_data', 
            'MDS': 'mds_data',
            'CIS': 'cis_data'
        }
    
    def collect_all_interfaces(self):
        """Collect data for all payment interfaces."""
        logger.info("Starting data collection for all interfaces")
        
        try:
            with next(get_db()) as app_db, next(get_oracle_db()) as oracle_db:
                for interface in self.interfaces:
                    self.collect_interface_data(interface, oracle_db, app_db)
                    
            logger.info("Data collection completed successfully")
            
        except Exception as e:
            logger.error(f"Data collection failed: {str(e)}")
            raise
    
    def collect_interface_data(self, interface: str, oracle_db: Session, app_db: Session):
        """Collect data for a specific interface."""
        logger.info(f"Collecting data for {interface} interface")
        
        try:
            # Get current timestamp
            current_time = datetime.utcnow()
            
            # Collect real-time metrics
            realtime_data = self._get_realtime_metrics(interface, oracle_db, current_time)
            self._save_realtime_metrics(interface, realtime_data, app_db, current_time)
            
            # Update interface status
            status_data = self._get_interface_status(interface, oracle_db, current_time)
            self._update_interface_status(interface, status_data, app_db)
            
            # Generate summaries (every 5 minutes)
            if current_time.minute % 5 == 0:
                self._generate_summaries(interface, oracle_db, app_db, current_time)
            
            app_db.commit()
            logger.info(f"Data collection for {interface} completed")
            
        except Exception as e:
            logger.error(f"Failed to collect data for {interface}: {str(e)}")
            app_db.rollback()
            raise
    
    def _get_realtime_metrics(self, interface: str, oracle_db: Session, current_time: datetime) -> Dict[str, Any]:
        """Get real-time metrics for the last 5min, 30min, and 1hour."""
        schema = self.oracle_schemas[interface]
        
        # Define time windows
        time_5min = current_time - timedelta(minutes=5)
        time_30min = current_time - timedelta(minutes=30)
        time_1hour = current_time - timedelta(hours=1)
        
        query = text(f"""
            SELECT 
                -- Last 5 minutes
                COUNT(CASE WHEN transaction_time >= :time_5min THEN 1 END) as transactions_5min,
                COUNT(CASE WHEN transaction_time >= :time_5min AND status = 'SUCCESS' THEN 1 END) as success_5min,
                AVG(CASE WHEN transaction_time >= :time_5min THEN processing_time_ms END) as avg_time_5min,
                
                -- Last 30 minutes  
                COUNT(CASE WHEN transaction_time >= :time_30min THEN 1 END) as transactions_30min,
                COUNT(CASE WHEN transaction_time >= :time_30min AND status = 'SUCCESS' THEN 1 END) as success_30min,
                
                -- Last hour
                COUNT(CASE WHEN transaction_time >= :time_1hour THEN 1 END) as transactions_1hour,
                COUNT(CASE WHEN transaction_time >= :time_1hour AND status = 'SUCCESS' THEN 1 END) as success_1hour,
                
                -- Latest transaction
                MAX(transaction_time) as last_transaction_time,
                (SELECT transaction_id FROM {schema}.transactions t2 
                 WHERE t2.transaction_time = (SELECT MAX(transaction_time) FROM {schema}.transactions t3 WHERE t3.transaction_time >= :time_1hour) 
                 LIMIT 1) as last_transaction_id
                 
            FROM {schema}.transactions
            WHERE transaction_time >= :time_1hour
        """)
        
        result = oracle_db.execute(query, {
            'time_5min': time_5min,
            'time_30min': time_30min, 
            'time_1hour': time_1hour
        }).fetchone()
        
        if result:
            return {
                'transactions_5min': result.transactions_5min or 0,
                'transactions_30min': result.transactions_30min or 0,
                'transactions_1hour': result.transactions_1hour or 0,
                'success_rate_5min': (result.success_5min / result.transactions_5min * 100) if result.transactions_5min > 0 else 0,
                'success_rate_30min': (result.success_30min / result.transactions_30min * 100) if result.transactions_30min > 0 else 0,
                'success_rate_1hour': (result.success_1hour / result.transactions_1hour * 100) if result.transactions_1hour > 0 else 0,
                'avg_response_time_5min': float(result.avg_time_5min) if result.avg_time_5min else 0,
                'last_transaction_time': result.last_transaction_time,
                'last_transaction_id': result.last_transaction_id
            }
        
        return {}
    
    def _get_interface_status(self, interface: str, oracle_db: Session, current_time: datetime) -> Dict[str, Any]:
        """Get overall interface status and daily statistics."""
        schema = self.oracle_schemas[interface]
        
        # Get today's date range
        today_start = current_time.replace(hour=0, minute=0, second=0, microsecond=0)
        
        query = text(f"""
            SELECT 
                COUNT(*) as total_today,
                COUNT(CASE WHEN status = 'SUCCESS' THEN 1 END) as success_today,
                COUNT(CASE WHEN status = 'REJECTED_TECHNICAL' THEN 1 END) as rejected_technical_today,
                COUNT(CASE WHEN status = 'REJECTED_FUNCTIONAL' THEN 1 END) as rejected_functional_today,
                AVG(processing_time_ms) as avg_processing_time,
                MAX(transaction_time) as last_transaction_time
            FROM {schema}.transactions
            WHERE transaction_time >= :today_start
        """)
        
        result = oracle_db.execute(query, {'today_start': today_start}).fetchone()
        
        if result:
            # Determine interface status
            last_transaction_age = (current_time - result.last_transaction_time).total_seconds() if result.last_transaction_time else float('inf')
            
            if last_transaction_age > 300:  # No transactions in 5 minutes
                status = 'OFFLINE'
            elif result.total_today > 0 and (result.success_today / result.total_today) < 0.8:  # Less than 80% success rate
                status = 'DEGRADED'
            else:
                status = 'ONLINE'
            
            return {
                'status': status,
                'total_today': result.total_today or 0,
                'success_today': result.success_today or 0,
                'rejected_technical_today': result.rejected_technical_today or 0,
                'rejected_functional_today': result.rejected_functional_today or 0,
                'avg_processing_time': float(result.avg_processing_time) if result.avg_processing_time else 0,
                'last_transaction_time': result.last_transaction_time
            }
        
        return {'status': 'OFFLINE'}
    
    def _save_realtime_metrics(self, interface: str, data: Dict[str, Any], app_db: Session, timestamp: datetime):
        """Save real-time metrics to application database."""
        if not data:
            return
            
        metrics = RealTimeMetricsTable(
            interface_name=interface,
            metric_timestamp=timestamp,
            transactions_last_5min=data.get('transactions_5min', 0),
            transactions_last_30min=data.get('transactions_30min', 0),
            transactions_last_hour=data.get('transactions_1hour', 0),
            success_rate_5min=data.get('success_rate_5min', 0),
            success_rate_30min=data.get('success_rate_30min', 0),
            success_rate_hour=data.get('success_rate_1hour', 0),
            avg_response_time_5min=data.get('avg_response_time_5min', 0),
            last_transaction_id=data.get('last_transaction_id')
        )
        
        app_db.add(metrics)
    
    def _update_interface_status(self, interface: str, data: Dict[str, Any], app_db: Session):
        """Update interface status in application database."""
        if not data:
            return
            
        # Check if interface status exists
        status_record = app_db.query(InterfaceStatusTable).filter(
            InterfaceStatusTable.interface_name == interface
        ).first()
        
        if status_record:
            # Update existing record
            status_record.status = data.get('status', 'UNKNOWN')
            status_record.last_transaction_time = data.get('last_transaction_time')
            status_record.total_transactions_today = data.get('total_today', 0)
            status_record.successful_transactions_today = data.get('success_today', 0)
            status_record.rejected_technical_today = data.get('rejected_technical_today', 0)
            status_record.rejected_functional_today = data.get('rejected_functional_today', 0)
            status_record.avg_processing_time_ms = data.get('avg_processing_time', 0)
        else:
            # Create new record
            status_record = InterfaceStatusTable(
                interface_name=interface,
                status=data.get('status', 'UNKNOWN'),
                last_transaction_time=data.get('last_transaction_time'),
                total_transactions_today=data.get('total_today', 0),
                successful_transactions_today=data.get('success_today', 0),
                rejected_technical_today=data.get('rejected_technical_today', 0),
                rejected_functional_today=data.get('rejected_functional_today', 0),
                avg_processing_time_ms=data.get('avg_processing_time', 0)
            )
            app_db.add(status_record)
    
    def _generate_summaries(self, interface: str, oracle_db: Session, app_db: Session, current_time: datetime):
        """Generate 5-minute, 30-minute, and hourly summaries."""
        schema = self.oracle_schemas[interface]
        
        # Generate 5-minute summary
        period_start = current_time.replace(second=0, microsecond=0) - timedelta(minutes=5)
        period_end = current_time.replace(second=0, microsecond=0)
        
        self._create_summary(interface, '5min', period_start, period_end, schema, oracle_db, app_db)
        
        # Generate 30-minute summary (every 30 minutes)
        if current_time.minute % 30 == 0:
            period_start = current_time.replace(second=0, microsecond=0) - timedelta(minutes=30)
            self._create_summary(interface, '30min', period_start, period_end, schema, oracle_db, app_db)
        
        # Generate hourly summary (every hour)
        if current_time.minute == 0:
            period_start = current_time.replace(second=0, microsecond=0) - timedelta(hours=1)
            self._create_summary(interface, '1hour', period_start, period_end, schema, oracle_db, app_db)
    
    def _create_summary(self, interface: str, period: str, start_time: datetime, end_time: datetime, 
                       schema: str, oracle_db: Session, app_db: Session):
        """Create a transaction summary for a specific period."""
        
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
            'start_time': start_time,
            'end_time': end_time
        }).fetchone()
        
        if result and result.total_transactions > 0:
            summary = TransactionSummaryTable(
                interface_name=interface,
                summary_period=period,
                period_start=start_time,
                period_end=end_time,
                total_transactions=result.total_transactions,
                successful_transactions=result.successful_transactions,
                rejected_technical=result.rejected_technical,
                rejected_functional=result.rejected_functional,
                avg_processing_time_ms=float(result.avg_processing_time) if result.avg_processing_time else 0,
                min_processing_time_ms=result.min_processing_time,
                max_processing_time_ms=result.max_processing_time
            )
            
            app_db.add(summary)
            logger.info(f"Created {period} summary for {interface}: {result.total_transactions} transactions")

    def generate_sample_data(self):
        """Generate sample payment transaction data for testing and demonstration."""
        logger.info("Generating sample payment transaction data")
        
        try:
            with next(get_oracle_db()) as oracle_db:
                # Generate sample transactions for each interface
                for interface in self.interfaces:
                    self._generate_interface_sample_data(interface, oracle_db)
                
                oracle_db.commit()
                
            # Now collect the generated data into the monitoring system
            self.collect_all_interfaces()
            
            logger.info("Sample data generation completed successfully")
            
        except Exception as e:
            logger.error(f"Sample data generation failed: {str(e)}")
            raise
    
    def _generate_interface_sample_data(self, interface: str, oracle_db: Session):
        """Generate sample transaction data for a specific interface."""
        schema = self.oracle_schemas[interface]
        current_time = datetime.utcnow()
        
        # Generate transactions for the last 24 hours
        transactions = []
        
        # Generate realistic transaction patterns
        for hour in range(24):
            hour_start = current_time - timedelta(hours=hour)
            
            # Simulate different transaction volumes by hour (peak hours have more transactions)
            if 8 <= hour_start.hour <= 18:  # Business hours
                base_transactions = random.randint(50, 150)
            elif 19 <= hour_start.hour <= 22:  # Evening
                base_transactions = random.randint(20, 80)
            else:  # Night/early morning
                base_transactions = random.randint(5, 30)
            
            for _ in range(base_transactions):
                # Random transaction time within the hour
                transaction_time = hour_start - timedelta(
                    minutes=random.randint(0, 59),
                    seconds=random.randint(0, 59)
                )
                
                # Generate transaction status with realistic distribution
                status_rand = random.random()
                if status_rand < 0.85:  # 85% success rate
                    status = 'SUCCESS'
                    processing_time = random.randint(50, 500)  # 50-500ms for successful transactions
                elif status_rand < 0.92:  # 7% technical rejections
                    status = 'REJECTED_TECHNICAL'
                    processing_time = random.randint(20, 200)  # Faster rejection
                else:  # 8% functional rejections
                    status = 'REJECTED_FUNCTIONAL'
                    processing_time = random.randint(30, 300)
                
                # Generate transaction ID
                transaction_id = f"{interface}_{int(transaction_time.timestamp())}_{random.randint(1000, 9999)}"
                
                if interface == 'ATM':
                    transaction_data = {
                        'transaction_id': transaction_id,
                        'atm_id': f"ATM_{random.randint(100, 999):03d}",
                        'transaction_type': random.choice(['WITHDRAWAL', 'BALANCE', 'TRANSFER']),
                        'amount': round(random.uniform(10.0, 1000.0), 2),
                        'status': status,
                        'rejection_code': f"E{random.randint(100, 999)}" if status != 'SUCCESS' else None,
                        'transaction_time': transaction_time,
                        'processing_time_ms': processing_time,
                        'card_type': random.choice(['VISA', 'MASTERCARD', 'AMEX'])
                    }
                elif interface == 'VISA':
                    transaction_data = {
                        'transaction_id': transaction_id,
                        'merchant_id': f"MERCH_{random.randint(100, 999):03d}",
                        'transaction_type': random.choice(['PURCHASE', 'REFUND', 'AUTHORIZATION']),
                        'amount': round(random.uniform(5.0, 2000.0), 2),
                        'currency_code': 'EUR',
                        'status': status,
                        'rejection_code': f"V{random.randint(100, 999)}" if status != 'SUCCESS' else None,
                        'transaction_time': transaction_time,
                        'processing_time_ms': processing_time,
                        'card_type': random.choice(['VISA', 'MASTERCARD', 'AMEX']),
                        'country_code': random.choice(['FR', 'US', 'GB', 'DE'])
                    }
                elif interface == 'MDS':
                    transaction_data = {
                        'transaction_id': transaction_id,
                        'service_type': random.choice(['DATA_SYNC', 'MERCHANT_UPDATE', 'CONFIG_CHANGE']),
                        'merchant_id': f"MERCH_{random.randint(100, 999):03d}",
                        'status': status,
                        'rejection_code': f"M{random.randint(100, 999)}" if status != 'SUCCESS' else None,
                        'transaction_time': transaction_time,
                        'processing_time_ms': processing_time,
                        'data_size_kb': random.randint(50, 500)
                    }
                elif interface == 'CIS':
                    transaction_data = {
                        'transaction_id': transaction_id,
                        'service_type': random.choice(['CARD_VALIDATION', 'BIN_LOOKUP', 'FRAUD_CHECK']),
                        'status': status,
                        'rejection_code': f"C{random.randint(100, 999)}" if status != 'SUCCESS' else None,
                        'transaction_time': transaction_time,
                        'processing_time_ms': processing_time,
                        'risk_score': random.randint(0, 100)
                    }
                
                transactions.append(transaction_data)
        
        # Insert transactions into Oracle simulation database
        if transactions:
            if interface == 'ATM':
                insert_query = text(f"""
                    INSERT INTO {schema}.transactions 
                    (transaction_id, atm_id, transaction_type, amount, status, rejection_code, 
                     transaction_time, processing_time_ms, card_type)
                    VALUES (:transaction_id, :atm_id, :transaction_type, :amount, :status, :rejection_code,
                            :transaction_time, :processing_time_ms, :card_type)
                    ON CONFLICT (transaction_id) DO NOTHING
                """)
            elif interface == 'VISA':
                insert_query = text(f"""
                    INSERT INTO {schema}.transactions 
                    (transaction_id, merchant_id, transaction_type, amount, currency_code, status, rejection_code,
                     transaction_time, processing_time_ms, card_type, country_code)
                    VALUES (:transaction_id, :merchant_id, :transaction_type, :amount, :currency_code, :status, :rejection_code,
                            :transaction_time, :processing_time_ms, :card_type, :country_code)
                    ON CONFLICT (transaction_id) DO NOTHING
                """)
            elif interface == 'MDS':
                insert_query = text(f"""
                    INSERT INTO {schema}.transactions 
                    (transaction_id, service_type, merchant_id, status, rejection_code,
                     transaction_time, processing_time_ms, data_size_kb)
                    VALUES (:transaction_id, :service_type, :merchant_id, :status, :rejection_code,
                            :transaction_time, :processing_time_ms, :data_size_kb)
                    ON CONFLICT (transaction_id) DO NOTHING
                """)
            elif interface == 'CIS':
                insert_query = text(f"""
                    INSERT INTO {schema}.transactions 
                    (transaction_id, service_type, status, rejection_code,
                     transaction_time, processing_time_ms, risk_score)
                    VALUES (:transaction_id, :service_type, :status, :rejection_code,
                            :transaction_time, :processing_time_ms, :risk_score)
                    ON CONFLICT (transaction_id) DO NOTHING
                """)
            
            oracle_db.execute(insert_query, transactions)
            logger.info(f"Generated {len(transactions)} sample transactions for {interface}")
