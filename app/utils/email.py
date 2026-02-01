"""Email utility for sending OTP codes."""
import asyncio
import socket
from typing import Optional
from email.message import EmailMessage
import smtplib
import logging

from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# 🔧 NETWORK FIX: Correctly Force IPv4 (Recursive-Safe)
# ------------------------------------------------------------------

# 1. Capture the ORIGINAL system function first
original_getaddrinfo = socket.getaddrinfo

# 2. Define the replacement that uses the ORIGINAL function
def _getaddrinfo_ipv4(host, port, family=0, type=0, proto=0, flags=0):
    # Use 'original_getaddrinfo' here, NOT 'socket.getaddrinfo' to avoid recursion
    return original_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)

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
    if not (settings.smtp_host and settings.smtp_password):
        logger.info(f"📧 OTP EMAIL (Simulated): To={to_email} OTP={otp}")
    
    # Send email in production (or if SMTP settings configured)
    if settings.smtp_host and settings.smtp_password:
        try:
            msg = EmailMessage()
            msg['Subject'] = subject
            msg['From'] = settings.email_from
            msg['To'] = to_email
            msg.set_content(html_body, subtype='html')

            logger.info(f"🚀 Connecting to {settings.smtp_host}:{settings.smtp_port}...")

            # 3. Apply the patch temporarily
            socket.getaddrinfo = _getaddrinfo_ipv4

            try:
                # Dynamic connection based on port
                if settings.smtp_port == 465:
                    # SSL Connection
                    with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port) as server:
                        server.login(settings.smtp_user, settings.smtp_password)
                        server.send_message(msg)
                else:
                    # TLS Connection (Port 587 and others)
                    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
                        server.starttls()  # Secure the connection
                        server.login(settings.smtp_user, settings.smtp_password)
                        server.send_message(msg)
            finally:
                # 4. ALWAYS Restore the original function immediately
                socket.getaddrinfo = original_getaddrinfo
                
            logger.info(f"✅ Email sent successfully to {to_email}")
            return True
        except Exception as e:
            logger.error(f"❌ Email sending failed: {e}")
            # Safety net: Ensure socket is restored even if it crashes
            if socket.getaddrinfo == _getaddrinfo_ipv4:
                 socket.getaddrinfo = original_getaddrinfo
            return False
            
    return True
