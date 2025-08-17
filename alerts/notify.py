import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import yagmail
from typing import List, Optional, Dict
from datetime import datetime
from app.config import settings

logger = logging.getLogger(__name__)

class NotificationService:
    """Service for sending notifications via email."""
    
    def __init__(self):
        self.smtp_server = settings.smtp_server
        self.smtp_port = settings.smtp_port
        self.smtp_username = settings.smtp_username
        self.smtp_password = settings.smtp_password
        
        # Use yagmail for simpler email sending if credentials are available
        self.use_yagmail = bool(self.smtp_username and self.smtp_password)
        
        if self.use_yagmail:
            try:
                self.yag = yagmail.SMTP(
                    user=self.smtp_username,
                    password=self.smtp_password,
                    host=self.smtp_server,
                    port=self.smtp_port
                )
                logger.info("Email service initialized with yagmail")
            except Exception as e:
                logger.error(f"Failed to initialize yagmail: {str(e)}")
                self.use_yagmail = False
    
    def send_email(self, to_email: str, subject: str, message: str, 
                   attachments: List[str] = None, html_content: str = None) -> bool:
        """Send email notification."""
        
        if not self.smtp_username or not self.smtp_password:
            logger.warning("Email credentials not configured, skipping email send")
            return False
        
        try:
            if self.use_yagmail:
                return self._send_with_yagmail(to_email, subject, message, attachments, html_content)
            else:
                return self._send_with_smtplib(to_email, subject, message, attachments, html_content)
                
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False
    
    def _send_with_yagmail(self, to_email: str, subject: str, message: str,
                          attachments: List[str] = None, html_content: str = None) -> bool:
        """Send email using yagmail."""
        try:
            contents = []
            
            if html_content:
                contents.append(html_content)
            else:
                contents.append(message)
            
            if attachments:
                contents.extend(attachments)
            
            self.yag.send(
                to=to_email,
                subject=subject,
                contents=contents
            )
            
            logger.info(f"Email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email with yagmail: {str(e)}")
            return False
    
    def _send_with_smtplib(self, to_email: str, subject: str, message: str,
                          attachments: List[str] = None, html_content: str = None) -> bool:
        """Send email using smtplib."""
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = self.smtp_username
            msg['To'] = to_email
            msg['Subject'] = subject
            
            # Add text content
            text_part = MIMEText(message, 'plain', 'utf-8')
            msg.attach(text_part)
            
            # Add HTML content if provided
            if html_content:
                html_part = MIMEText(html_content, 'html', 'utf-8')
                msg.attach(html_part)
            
            # Add attachments
            if attachments:
                for file_path in attachments:
                    try:
                        with open(file_path, 'rb') as attachment:
                            part = MIMEBase('application', 'octet-stream')
                            part.set_payload(attachment.read())
                            encoders.encode_base64(part)
                            part.add_header(
                                'Content-Disposition',
                                f'attachment; filename= {file_path.split("/")[-1]}'
                            )
                            msg.attach(part)
                    except Exception as e:
                        logger.error(f"Failed to attach file {file_path}: {str(e)}")
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)
            
            logger.info(f"Email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email with smtplib: {str(e)}")
            return False
    
    def send_bulk_email(self, recipients: List[str], subject: str, message: str,
                       attachments: List[str] = None, html_content: str = None) -> Dict[str, bool]:
        """Send email to multiple recipients."""
        results = {}
        
        for recipient in recipients:
            if recipient and '@' in recipient:
                results[recipient] = self.send_email(
                    recipient, subject, message, attachments, html_content
                )
            else:
                logger.warning(f"Invalid email address: {recipient}")
                results[recipient] = False
        
        successful = sum(1 for success in results.values() if success)
        logger.info(f"Bulk email sent: {successful}/{len(recipients)} successful")
        
        return results
    
    def send_alert_notification(self, alert_name: str, metric_value: float,
                              threshold: str, recipients: List[str]) -> bool:
        """Send alert notification email."""
        
        subject = f"🚨 ALERT: {alert_name}"
        
        message = f"""
MONETIQUE MONITORING ALERT

Alert: {alert_name}
Current Value: {metric_value}
Threshold: {threshold}
Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}

This is an automated alert from the Monetique Monitoring System.
Please investigate the issue immediately.

---
Monetique Monitoring Dashboard
        """
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f8f9fa;">
            <div style="max-width: 600px; margin: 0 auto; background-color: white; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                <div style="background: linear-gradient(135deg, #dc3545 0%, #c82333 100%); color: white; padding: 20px; border-radius: 8px 8px 0 0;">
                    <h1 style="margin: 0; font-size: 24px;">🚨 SYSTEM ALERT</h1>
                    <p style="margin: 5px 0 0 0; opacity: 0.9;">Monetique Monitoring System</p>
                </div>
                <div style="padding: 30px;">
                    <h2 style="color: #dc3545; margin-top: 0;">{alert_name}</h2>
                    <div style="background-color: #f8f9fa; padding: 20px; border-radius: 6px; margin: 20px 0;">
                        <p style="margin: 0;"><strong>Current Value:</strong> {metric_value}</p>
                        <p style="margin: 10px 0 0 0;"><strong>Threshold:</strong> {threshold}</p>
                        <p style="margin: 10px 0 0 0;"><strong>Time:</strong> {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}</p>
                    </div>
                    <p style="color: #6c757d;">This is an automated alert. Please investigate the issue immediately.</p>
                </div>
                <div style="background-color: #f8f9fa; padding: 15px; border-radius: 0 0 8px 8px; text-align: center; color: #6c757d; font-size: 12px;">
                    Monetique Monitoring Dashboard
                </div>
            </div>
        </body>
        </html>
        """
        
        results = self.send_bulk_email(recipients, subject, message, html_content=html_content)
        return any(results.values())
