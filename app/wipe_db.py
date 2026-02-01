import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load your .env file so we can find the database
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("Error: Could not find DATABASE_URL in .env")
else:
    print(f"Connecting to: {DATABASE_URL}")
    engine = create_engine(DATABASE_URL)

    with engine.connect() as connection:
        print("⚠️  Wiping all tables from the database...")
        # This forces a complete reset of the public schema
        connection.execute(text("DROP SCHEMA public CASCADE;"))
        connection.execute(text("CREATE SCHEMA public;"))
        connection.commit()
        print("✅ Database is now 100% empty and ready for fresh migrations.")