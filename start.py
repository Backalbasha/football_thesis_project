r"""
Quick-start script. Run from d:\Projects\Fotbal:

    py start.py

This will:
  1. Verify the database connection
  2. Start the FastAPI server on http://localhost:8000
"""

import subprocess
import sys
import os
from dotenv import load_dotenv

def check_db():
    try:
        import psycopg2
        load_dotenv()
        db_pass = os.getenv("DB_PASS", "football_db")
        conn = psycopg2.connect(
            host="localhost", port=5432,
            user="postgres", password=db_pass,
            dbname="football_bzzoiro"
        )
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM matches")
        count = cur.fetchone()[0]
        conn.close()
        print(f"[OK] Database connected. {count} matches in DB.")
        return True
    except Exception as e:
        print(f"[ERROR] Database connection failed: {e}")
        print("Make sure Docker is running and pg_football container is started:")
        print("  docker start pg_football")
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("  Football Platform – Starting Up")
    print("=" * 50)

    if not check_db():
        sys.exit(1)

    print("\n[INFO] Starting FastAPI server at http://localhost:8000")
    print("[INFO] Press Ctrl+C to stop\n")

    cmd = [sys.executable, "-m", "uvicorn",
           "bzzoiro_platform.api.main:app",
           "--host", "0.0.0.0",
           "--port", "8000",
           "--reload"]
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n[INFO] Server stopped.")
