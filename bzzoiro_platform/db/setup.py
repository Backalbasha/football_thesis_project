"""
Database setup script for football_bzzoiro.
Creates the database and all tables from schema.sql.
Run: py db/setup.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from pathlib import Path

DB_USER = "postgres"
import os
from dotenv import load_dotenv
load_dotenv()
DB_PASS = os.getenv("DB_PASS", "football_db")
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "football_bzzoiro"

SCHEMA_FILE = Path(__file__).parent / "schema.sql"


def create_database():
    """Create the database if it doesn't exist."""
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname="postgres"
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
    exists = cur.fetchone()

    if not exists:
        cur.execute(f"CREATE DATABASE {DB_NAME}")
        print(f"[OK] Database '{DB_NAME}' created.")
    else:
        print(f"[INFO] Database '{DB_NAME}' already exists.")

    cur.close()
    conn.close()


def apply_schema():
    """Apply schema.sql to the target database."""
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    cur = conn.cursor()

    print(f"[INFO] Applying schema from {SCHEMA_FILE}...")
    with open(SCHEMA_FILE, "r") as f:
        sql = f.read()

    cur.execute(sql)
    conn.commit()
    print("[OK] Schema applied successfully.")

    cur.execute("""
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename;
    """)
    tables = [row[0] for row in cur.fetchall()]
    print(f"[OK] Tables in DB: {', '.join(tables)}")

    cur.close()
    conn.close()


if __name__ == "__main__":
    print("=== Football Platform DB Setup ===")
    try:
        create_database()
        apply_schema()
        print("\n[DONE] Database is ready!")
    except Exception as e:
        print(f"\n[ERROR] {e}")
        print("\nMake sure PostgreSQL is running and credentials are correct.")
        print(f"  Host: {DB_HOST}:{DB_PORT}")
        print(f"  User: {DB_USER}")
        print(f"  Pass: {DB_PASS}")
        sys.exit(1)
