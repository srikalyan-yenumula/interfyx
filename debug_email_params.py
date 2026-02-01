import asyncio
import logging
import sys
from app.utils.email import send_otp_email

# Configure logging to see output
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

async def main():
    print("Testing RESEND API email sending...")
    to_email = "okaticheppali@gmail.com" # Using the admin email from env
    otp = "889900"
    
    try:
        result = await send_otp_email(to_email, otp)
        print(f"Result: {result}")
    except Exception as e:
        print(f"Exception happened: {e}")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
