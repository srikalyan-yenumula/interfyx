import os
import resend

resend.api_key = "re_i4wgpUqQ_9PxzKWtbMAMHVHSZygci7GPr"

params = {
    "from": "Interfyx <onboarding@resend.dev>",
    "to": ["okaticheppali@gmail.com"],
    "subject": "Test Email",
    "html": "<strong>It works!</strong>",
}

print("Sending...")
try:
    r = resend.Emails.send(params)
    print(f"Success: {r}")
except Exception as e:
    print(f"Error: {e}")
