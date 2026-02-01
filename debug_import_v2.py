import sys
import traceback

with open("error_log.txt", "w") as f:
    try:
        print("Attempting to import app.main...")
        from app.main import app
        print("Import successful!")
    except Exception:
        f.write(traceback.format_exc())
        print("Error occurred. Logged to error_log.txt")
