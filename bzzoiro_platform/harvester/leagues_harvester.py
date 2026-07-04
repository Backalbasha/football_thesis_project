import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
import logging
import psycopg2

from db.config import DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME
from harvester.harvest import APIClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("leagues_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_seasons(conn, league_id, seasons):
    saved_count = 0
    for s in seasons:
        sid = s["id"]
        name = s.get("name")
        year = s.get("year")
        start_date = s.get("start_date")
        end_date = s.get("end_date")
        is_current = s.get("is_current", False)
        
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO seasons (id, league_id, name, year, start_date, end_date, is_current)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    league_id = EXCLUDED.league_id,
                    name = EXCLUDED.name,
                    year = EXCLUDED.year,
                    start_date = EXCLUDED.start_date,
                    end_date = EXCLUDED.end_date,
                    is_current = EXCLUDED.is_current
            """, (sid, league_id, name, str(year) if year else None, start_date, end_date, is_current))
        saved_count += 1
    return saved_count

def save_leagues(conn, api, leagues, fetch_seasons=False):
    saved_count = 0
    for l in leagues:
        lid = l["id"]
        name = l.get("name")
        country = l.get("country")
        is_women = l.get("is_women", False)
        is_active = l.get("is_active", True)
        
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO leagues (id, name, country, is_women, is_active)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    country = EXCLUDED.country,
                    is_women = EXCLUDED.is_women,
                    is_active = EXCLUDED.is_active
            """, (lid, name, country, is_women, is_active))
        
        current_season = l.get("current_season")
        if current_season:
            save_seasons(conn, lid, [current_season])

        if fetch_seasons:
            log.info(f"Fetching all seasons for league {lid}...")
            data = api.get(f"/leagues/{lid}/seasons/")
            if data and data.get("seasons"):
                save_seasons(conn, lid, data["seasons"])
                
        saved_count += 1
    return saved_count

def harvest_leagues(only_league_id=None, max_records=None, fetch_seasons=False):
    api = APIClient()
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    conn.autocommit = True

    total_processed = 0

    if only_league_id:
        log.info(f"Fetching league {only_league_id}...")
        data = api.get(f"/leagues/{only_league_id}/")
        if data and "id" in data:
            saved = save_leagues(conn, api, [data], fetch_seasons)
            total_processed += saved
        else:
            log.info(f"Could not fetch single league {only_league_id}. It might not have a detail endpoint.")
    else:
        url = "/leagues/"
        params = {"limit": 50, "offset": 0}
        
        while True:
            if max_records and total_processed >= max_records:
                break
            log.info(f"Fetching leagues offset={params['offset']}")
            data = api.get(url, params=params)
            if not data or not data.get("results"):
                log.info("No more results or error fetching.")
                break
                
            results = data["results"]
            saved = save_leagues(conn, api, results, fetch_seasons)
            total_processed += saved
            
            if not data.get("next"):
                break
                
            params["offset"] += params["limit"]

    log.info(f"Finished processing {total_processed} leagues.")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Leagues Harvester")
    parser.add_argument("--league", type=int, help="Only harvest a specific league ID")
    parser.add_argument("--max", type=int, help="Max leagues to harvest")
    parser.add_argument("--seasons", action="store_true", help="Fetch all historical seasons for each league")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()

    harvest_leagues(only_league_id=args.league, max_records=args.max, fetch_seasons=args.seasons)
