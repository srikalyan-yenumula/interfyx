"""Email utility for sending OTP codes using Resend API."""
import asyncio
import logging
import resend
from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Configure Resend
if settings.resend_api_key:
    resend.api_key = settings.resend_api_key

async def send_otp_email(to_email: str, otp: str) -> bool:
    """
    Send OTP code via email using Resend API.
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
    
    # 1. Check Config
    if not settings.resend_api_key:
        logger.info(f"📧 OTP EMAIL (Simulated - No API Key): To={to_email} OTP={otp}")
        return True
    
    # 2. Send via Resend
    try:
        logger.info(f"🚀 Sending email to {to_email} via Resend API...")
        
        params = {
            "from": "onboarding@resend.dev", # REQUIRED for Resend testing mode
            "to": [to_email],
            "subject": subject,
            "html": html_body,
        }
        
        # Run synchronous API call in a thread to avoid blocking event loop
        # Note: resend.Emails.send is synchronous
        response = await asyncio.to_thread(resend.Emails.send, params)
        
        logger.info(f"✅ Email sent successfully. ID: {response.get('id')}")
        return True

    except Exception as e:
        logger.error(f"❌ Resend API Failed: {e}")
        return False
