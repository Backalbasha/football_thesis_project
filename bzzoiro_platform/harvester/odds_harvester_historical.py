"""
Historical Odds Harvester for Project Fotbal

Fetches closing odds for FINISHED matches already existing in the database
that do not yet have odds recorded.
"""

import sys
import os
import time
import requests
import json
import psycopg2
from psycopg2.extras import execute_values
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.config import DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME

BASE_URL   = "https://sports.bzzoiro.com/api/v2"
import os
from dotenv import load_dotenv

load_dotenv()

API_TOKEN  = os.getenv("BZZOIRO_API_KEY", "")
HEADERS    = {"Authorization": f"Token {API_TOKEN}", "Content-Type": "application/json"}
DELAY      = 0.3

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("odds_hist")

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS, dbname=DB_NAME
    )

def get_matches_without_odds(conn, skip_ids):
    """Get finished matches that have no records in match_odds_closing."""
    with conn.cursor() as cur:
        query = """
            SELECT id FROM matches 
            WHERE status = 'finished' 
              AND id NOT IN (SELECT DISTINCT match_id FROM match_odds_closing)
        """
        if skip_ids:
            query += f" AND id NOT IN ({','.join(map(str, skip_ids))})"
        query += " ORDER BY event_date DESC"
        
        cur.execute(query)
        return [r[0] for r in cur.fetchall()]

def fetch_odds_from_api(match_id):
    """Fetch odds from API for a specific match."""
    url = f"{BASE_URL}/odds/?event_id={match_id}"
    try:
        time.sleep(DELAY)
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        data = r.json()
        if data.get("count", 0) > 0 or "markets" in data:
            return data
        return None
    except Exception as e:
        log.warning(f"Failed to fetch odds for {match_id}: {e}")
        return None

def process_odds_data(match_id, odds_data):
    """Flatten the API odds response into DB rows for match_odds_closing."""
    rows = []
    
    if "markets" in odds_data:
        markets = odds_data["markets"]
        for market_name, market_data in markets.items():
            if isinstance(market_data, dict):
                 for outcome, outcome_data in market_data.items():
                     if isinstance(outcome_data, dict):
                         bookmaker = outcome_data.get("bookmaker_name", "Unknown")
                         odds = outcome_data.get("best_odds") or outcome_data.get("odds")
                         prob = outcome_data.get("implied_probability")
                         mov = outcome_data.get("movement")
                         if odds:
                             rows.append((match_id, bookmaker, market_name, outcome, odds, prob, mov))
    elif "results" in odds_data:
        for item in odds_data["results"]:
            bookmaker = item.get("bookmaker_name", "Unknown")
            market_name = item.get("market", "Unknown")
            outcome = item.get("outcome", "Unknown")
            odds = item.get("decimal_odds")
            prob = item.get("implied_probability")
            mov = item.get("movement")
            if odds:
                rows.append((match_id, bookmaker, market_name, outcome, odds, prob, mov))

    return rows

def save_odds_to_db(conn, rows):
    if not rows:
        return
    with conn.cursor() as cur:
        execute_values(cur, """
            INSERT INTO match_odds_closing (
                match_id, bookmaker, market, outcome, odds, implied_probability, movement
            ) VALUES %s
            ON CONFLICT (match_id, bookmaker, market, outcome) DO NOTHING
        """, rows)
    conn.commit()

def run_historical_harvester():
    log.info("Starting Historical Odds Harvester...")
    
    no_odds_file = os.path.join(os.path.dirname(__file__), "no_odds.json")
    skipped_matches = []
    if os.path.exists(no_odds_file):
        with open(no_odds_file, "r") as f:
            skipped_matches = json.load(f)

    conn = get_db_connection()
    matches = get_matches_without_odds(conn, skipped_matches)
    
    if not matches:
        log.info("No new finished matches without odds found.")
        conn.close()
        return
        
    log.info(f"Found {len(matches)} finished matches without odds.")
    
    newly_skipped = []
    for count, mid in enumerate(matches, 1):
        if count % 50 == 0:
            log.info(f"Processed {count}/{len(matches)} matches...")
            
        odds_data = fetch_odds_from_api(mid)
        if odds_data:
            rows = process_odds_data(mid, odds_data)
            if rows:
                save_odds_to_db(conn, rows)
                log.info(f"Saved {len(rows)} odds for match {mid}.")
            else:
                log.debug(f"Match {mid} returned odds structure but no parsable rows.")
                newly_skipped.append(mid)
        else:
            log.debug(f"Match {mid} has no odds available.")
            newly_skipped.append(mid)

    if newly_skipped:
        skipped_matches.extend(newly_skipped)
        with open(no_odds_file, "w") as f:
            json.dump(skipped_matches, f)
            
    conn.close()
    log.info("Historical Odds Harvester finished.")

if __name__ == "__main__":
    run_historical_harvester()
