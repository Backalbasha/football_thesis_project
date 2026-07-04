"""
Live Odds Harvester for Project Fotbal

Fetches odds continuously for matches that are 'notstarted' or 'inprogress' in the database.
Stores snapshots into match_odds_prematch or match_odds_in_game.
"""

import sys
import os
import time
import requests
import psycopg2
from psycopg2.extras import execute_values
import logging
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.config import DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME

BASE_URL   = "https://sports.bzzoiro.com/api/v2"
import os
from dotenv import load_dotenv

load_dotenv()

API_TOKEN  = os.getenv("BZZOIRO_API_KEY", "")
HEADERS    = {"Authorization": f"Token {API_TOKEN}", "Content-Type": "application/json"}
DELAY      = 0.5  # Polling delay between matches
LOOP_DELAY = 60   # Wait 60 seconds before polling all matches again

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("odds_live")

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS, dbname=DB_NAME
    )

def get_active_matches(conn):
    """Get matches that are upcoming (next 2 days) or currently in progress."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, status, current_minute, event_date
            FROM matches 
            WHERE status IN ('inprogress', 'notstarted')
              AND event_date >= NOW() - INTERVAL '2 hours'
              AND event_date <= NOW() + INTERVAL '2 days'
        """)
        return cur.fetchall()

def fetch_odds_from_api(match_id):
    url = f"{BASE_URL}/odds/?event_id={match_id}"
    try:
        time.sleep(DELAY)
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        data = r.json()
        if data.get("count", 0) > 0 or "markets" in data:
            return data
        return None
    except Exception as e:
        log.warning(f"Failed to fetch odds for {match_id}: {e}")
        return None

def process_odds_data(odds_data):
    """Extract bookmaker rows from the API odds response."""
    parsed = []
    
    if "markets" in odds_data:
        markets = odds_data["markets"]
        for market_name, market_data in markets.items():
            if isinstance(market_data, dict):
                 for outcome, outcome_data in market_data.items():
                     if isinstance(outcome_data, dict):
                         bookmaker = outcome_data.get("bookmaker_name", "Unknown")
                         odds = outcome_data.get("best_odds") or outcome_data.get("odds")
                         prob = outcome_data.get("implied_probability")
                         if odds:
                             parsed.append((bookmaker, market_name, outcome, odds, prob))
    elif "results" in odds_data:
        for item in odds_data["results"]:
            bookmaker = item.get("bookmaker_name", "Unknown")
            market_name = item.get("market", "Unknown")
            outcome = item.get("outcome", "Unknown")
            odds = item.get("decimal_odds")
            prob = item.get("implied_probability")
            if odds:
                parsed.append((bookmaker, market_name, outcome, odds, prob))
    return parsed

def save_prematch_odds(conn, match_id, parsed_odds):
    rows = [(match_id, b, m, o, val, prob) for (b, m, o, val, prob) in parsed_odds]
    if not rows:
        return
    with conn.cursor() as cur:
        execute_values(cur, """
            INSERT INTO match_odds_prematch (
                match_id, bookmaker, market, outcome, odds, implied_probability
            ) VALUES %s
        """, rows)
    conn.commit()

def save_ingame_odds(conn, match_id, current_minute, parsed_odds):
    rows = [(match_id, b, m, o, val, prob, current_minute) for (b, m, o, val, prob) in parsed_odds]
    if not rows:
        return
    with conn.cursor() as cur:
        execute_values(cur, """
            INSERT INTO match_odds_in_game (
                match_id, bookmaker, market, outcome, odds, implied_probability, match_minute
            ) VALUES %s
        """, rows)
    conn.commit()

def run_live_harvester():
    log.info("Starting Live Odds Harvester... (Press Ctrl+C to stop)")
    while True:
        try:
            conn = get_db_connection()
            matches = get_active_matches(conn)
            if not matches:
                log.info("No active or upcoming matches found. Sleeping...")
            else:
                log.info(f"Polling odds for {len(matches)} matches...")
                for mid, status, current_minute, event_date in matches:
                    odds_data = fetch_odds_from_api(mid)
                    if odds_data:
                        parsed = process_odds_data(odds_data)
                        if parsed:
                            if status == "inprogress":
                                save_ingame_odds(conn, mid, current_minute, parsed)
                            else:
                                save_prematch_odds(conn, mid, parsed)
                            log.debug(f"Saved {len(parsed)} odds for {status} match {mid}.")
            conn.close()
        except Exception as e:
            log.error(f"Error in harvester loop: {e}")
            
        time.sleep(LOOP_DELAY)

if __name__ == "__main__":
    run_live_harvester()
