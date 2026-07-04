"""
Shared database connection pool for FastAPI.
Uses SQLAlchemy engine with connection pooling.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

DB_USER = "postgres"
import os
from dotenv import load_dotenv
load_dotenv()
DB_PASS = os.getenv("DB_PASS", "football_db")
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "football_bzzoiro"

DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency – yields a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def query(sql: str, params: dict = None):
    """Helper: run a raw SQL query and return list of dicts."""
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        cols = result.keys()
        return [dict(zip(cols, row)) for row in result.fetchall()]
