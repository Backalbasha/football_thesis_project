"""
Database configuration for the bzzoiro platform.
PostgreSQL connection settings.
"""

import os
from dotenv import load_dotenv

load_dotenv()

DB_USER = "postgres"
DB_PASS = os.getenv("DB_PASS", "football_db")
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "football_bzzoiro"

DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

DSN = f"host={DB_HOST} port={DB_PORT} dbname={DB_NAME} user={DB_USER} password={DB_PASS}"
