"""Email utility for sending OTP codes."""
import asyncio
from typing import Optional
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from app.config import get_settings

settings = get_settings()


async def send_otp_email(to_email: str, otp: str) -> bool:
    """
    Send OTP code via email.
    
    For MVP/development, this logs the OTP instead of actually sending.
    In production, configure SMTP settings properly.
    """
    subject = "Campus Interview Platform - Your Login Code"
    
    html_body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 40px; text-align: center;">
            <h1 style="color: white; margin: 0;">Campus Interview Platform</h1>
        </div>
        <div style="padding: 40px; background: #f9fafb;">
            <h2 style="color: #1f2937;">Your Login Code</h2>
            <p style="color: #4b5563; font-size: 16px;">
                Use the following code to complete your login. This code expires in {settings.otp_expire_minutes} minutes.
            </p>
            <div style="background: white; border-radius: 8px; padding: 30px; text-align: center; margin: 30px 0;">
                <span style="font-size: 36px; font-weight: bold; letter-spacing: 8px; color: #4f46e5;">
                    {otp}
                </span>
            </div>
            <p style="color: #6b7280; font-size: 14px;">
                If you didn't request this code, you can safely ignore this email.
            </p>
        </div>
        <div style="padding: 20px; text-align: center; color: #9ca3af; font-size: 12px;">
            <p>Campus Interview Platform &copy; 2024</p>
        </div>
    </body>
    </html>
    """
    
    # Development/MVP: Only log if SMTP is NOT configured
    import sys
    import logging
    logger = logging.getLogger(__name__)

    if not (settings.smtp_host and settings.smtp_password):
        logger.info(f"📧 OTP EMAIL (Simulated): To={to_email} OTP={otp}")
        # Keep stderr print for manual development visibility if needed, but for "production check" clean is better.
        # I'll just keep the logger.info which goes to console usually.
    
    # Send email in production (or if SMTP settings configured)
    if settings.smtp_host and settings.smtp_password:
        try:
            import aiosmtplib
            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = settings.email_from
            message["To"] = to_email
            message.attach(MIMEText(html_body, "html"))
            
            await aiosmtplib.send(
                message,
                hostname=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_user,
                password=settings.smtp_password,
                start_tls=True,
            )
            logger.info(f"✅ Email sent to {to_email}")
            return True
        except Exception as e:
            logger.error(f"❌ Email sending failed: {e}")
            return False
            
    return True
