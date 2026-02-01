import os
import resend
import logging

# Enable debug logging for HTTP requests
logging.basicConfig(level=logging.DEBUG)

# Hardcode the key to be sure
resend.api_key = "re_i4wgpUqQ_9PxzKWtbMAMHVHSZygci7GPr"

# Address to test - MUST BE YOUR RESEND SIGNUP EMAIL
to_email = "okaticheppali@gmail.com"  # Using admin email as it's likely the signup one

print(f"Testing Resend with Key: {resend.api_key[:5]}...")
print(f"Sending to: {to_email}")

params = {
    "from": "onboarding@resend.dev",
    "to": [to_email],
    "subject": "Resend Diagnostic Test",
    "html": "<strong>If you see this, the API works!</strong>",
}

try:
    print("Sending request...")
    r = resend.Emails.send(params)
    print("\n✅ SUCCESS! Response:")
    print(r)
except Exception as e:
    print("\n❌ FAILED! Error:")
    print(e)
