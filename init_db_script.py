import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import os
from urllib.parse import urlparse

# Default to the value in .env if available, otherwise hardcoded default
DATABASE_URL = "postgresql://postgres:password@localhost:5432/campus_interview_db"

def create_database():
    try:
        # read from .env manually if needed or just parse the string above
        # For this script we'll just try to connect to 'postgres' db to create the target db
        
        # Parse the target URL
        url = urlparse(DATABASE_URL)
        dbname = url.path[1:]
        user = url.username
        password = url.password
        host = url.hostname
        port = url.port
        
        print(f"Checking database: {dbname}")
        
        # Connect to default 'postgres' database
        con = psycopg2.connect(
            dbname='postgres',
            user=user, 
            host=host,
            password=password,
            port=port
        )
        con.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = con.cursor()
        
        # Check if exists
        cur.execute(f"SELECT 1 FROM pg_catalog.pg_database WHERE datname = '{dbname}'")
        exists = cur.fetchone()
        
        if not exists:
            print(f"Creating database {dbname}...")
            cur.execute(f"CREATE DATABASE {dbname}")
            print("Database created successfully.")
        else:
            print(f"Database {dbname} already exists.")
            
        cur.close()
        con.close()
        
    except Exception as e:
        print(f"Error creating database: {e}")
        # Print hint about credentials
        print("Ensure PostgreSQL is running and credentials in .env are correct.")

if __name__ == "__main__":
    create_database()
