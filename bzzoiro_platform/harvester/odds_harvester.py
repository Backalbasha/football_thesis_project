import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
import logging
import psycopg2
import json

from db.config import DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME
from harvester.harvest import APIClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("odds_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_bookmakers(conn, bookmakers):
    saved_count = 0
    for b in bookmakers:
        slug = b["slug"]
        name = b.get("name")
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO bookmakers (slug, name)
                VALUES (%s, %s)
                ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name
            """, (slug, name))
        saved_count += 1
    return saved_count

def harvest_odds(max_records=None):
    api = APIClient()
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    conn.autocommit = True

    log.info("Fetching bookmakers...")
    data = api.get("/bookmakers/")
    if data and data.get("results"):
        save_bookmakers(conn, data["results"])
        log.info(f"Saved {len(data['results'])} bookmakers.")

    log.info("Odds harvester complete. (Match odds are typically harvested per match via harvest.py)")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Odds/Bookmakers Harvester")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()
    harvest_odds()
