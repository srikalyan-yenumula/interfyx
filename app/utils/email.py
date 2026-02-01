"""Email utility for sending OTP codes."""
import asyncio
import socket
import logging
from email.message import EmailMessage
from typing import Optional

import aiosmtplib
from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

async def resolve_ipv4(hostname: str, port: int) -> Optional[str]:
    """Manually resolve hostname to IPv4 address to bypass IPv6 routing issues."""
    try:
        # socket.AF_INET forces IPv4
        addr_info = await asyncio.get_event_loop().getaddrinfo(
            hostname, port, family=socket.AF_INET
        )
        if addr_info:
            # Return the first IPv4 address found (e.g., '142.250.1.108')
            return addr_info[0][4][0]
    except Exception as e:
        logger.warning(f"⚠️ IPv4 Resolution failed for {hostname}: {e}")
    return None

async def send_email_async(
    message: EmailMessage, 
    host: str, 
    port: int, 
    username: str, 
    password: str
) -> bool:
    """Helper to send email using aiosmtplib."""
    try:
        # Determine strict SSL vs STARTTLS
        if port == 465:
            await aiosmtplib.send(
                message,
                hostname=host,
                port=port,
                username=username,
                password=password,
                use_tls=True,       # SSL wrapper from start
                timeout=15          # 15s timeout
            )
        else:
            await aiosmtplib.send(
                message,
                hostname=host,
                port=port,
                username=username,
                password=password,
                use_tls=False,      # Don't wrap immediately
                start_tls=True,     # Upgrade via STARTTLS
                timeout=15,         # 15s timeout
                validate_certs=False # Relax cert validation for fallback
            )
        return True
    except Exception as e:
        # Re-raise to allow fallback logic to handle it
        raise e

async def send_otp_email(to_email: str, otp: str) -> bool:
    """
    Send OTP code via email.
    Uses aiosmtplib for non-blocking I/O and implements smart fallback to IPv4.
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
    
    # 1. Dev/MVP Check
    if not (settings.smtp_host and settings.smtp_password):
        logger.info(f"📧 OTP EMAIL (Simulated): To={to_email} OTP={otp}")
        return True
    
    # 2. Prepare Message
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = settings.email_from
    msg['To'] = to_email
    msg.set_content(html_body, subtype='html')

    # 3. Attempt Sending with Catch/Retry Logic
    try:
        # ATTEMPT 1: Standard Connection (System Routing)
        logger.info(f"🚀 Connecting to {settings.smtp_host}:{settings.smtp_port} (Attempt 1)...")
        await send_email_async(msg, settings.smtp_host, settings.smtp_port, settings.smtp_user, settings.smtp_password)
        logger.info(f"✅ Email sent successfully to {to_email}")
        return True

    except Exception as e1:
        logger.warning(f"⚠️ Attempt 1 failed ({type(e1).__name__}): {e1}")
        
        # ATTEMPT 2: Force IPv4 Fallback
        try:
            logger.info("🔄 Initiating IPv4 Fallback...")
            ipv4_host = await resolve_ipv4(settings.smtp_host, settings.smtp_port)
            
            if not ipv4_host:
                logger.error("❌ Could not resolve IPv4 address for fallback.")
                return False
                
            logger.info(f"🚀 Connecting to {ipv4_host}:{settings.smtp_port} (Attempt 2 - IPv4 explicitly)...")
            
            # NOTE: We pass the IP as hostname, but we must verify the original hostname 
            # if we were strictly validating certs. Here we relax it for compatibility.
            await send_email_async(msg, ipv4_host, settings.smtp_port, settings.smtp_user, settings.smtp_password)
            logger.info(f"✅ Email sent successfully using IPv4 Fallback ({ipv4_host})")
            return True
            
        except Exception as e2:
            logger.warning(f"⚠️ Attempt 2 (IPv4) failed: {e2}")

            # ATTEMPT 3: Emergency Fallback to Port 465 (SSL)
            # Accessing Port 587 might be blocked by the cloud provider firewall.
            # We try Port 465 which uses a different protocol (Implicit SSL).
            try:
                logger.info("🔄 Initiating Emergency Fallback to Port 465 (SSL)...")
                # Use IPv4 if we found it, otherwise hostname
                target_host = ipv4_host if ipv4_host else settings.smtp_host
                
                logger.info(f"🚀 Connecting to {target_host}:465 (Attempt 3 - Force SSL)...")
                
                await send_email_async(
                    msg, 
                    target_host, 
                    465,  # Force Port 465
                    settings.smtp_user, 
                    settings.smtp_password
                )
                logger.info(f"✅ Email sent successfully using Port 465 Fallback")
                return True
                
            except Exception as e3:
                logger.error(f"❌ ALL ATTEMPTS FAILED. Verify your cloud provider allows outbound SMTP. Last Error: {e3}")
                return False


