import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
import logging
import psycopg2

from db.config import DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME
from harvester.harvest import APIClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("venues_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_venues(conn, venues):
    saved_count = 0
    for v in venues:
        vid = v["id"]
        name = v.get("name")
        city = v.get("city")
        country = v.get("country")
        capacity = v.get("capacity")
        country_code = v.get("country_code")
        latitude = v.get("latitude")
        longitude = v.get("longitude")
        pitch_length_m = v.get("pitch_length_m")
        pitch_width_m = v.get("pitch_width_m")
        built_year = v.get("built_year")
        home_team_id = v.get("home_team_id")

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO venues (
                    id, name, city, country, capacity, country_code,
                    latitude, longitude, pitch_length_m, pitch_width_m,
                    built_year, home_team_id
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s
                ) ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    city = EXCLUDED.city,
                    country = EXCLUDED.country,
                    capacity = EXCLUDED.capacity,
                    country_code = EXCLUDED.country_code,
                    latitude = EXCLUDED.latitude,
                    longitude = EXCLUDED.longitude,
                    pitch_length_m = EXCLUDED.pitch_length_m,
                    pitch_width_m = EXCLUDED.pitch_width_m,
                    built_year = EXCLUDED.built_year,
                    home_team_id = EXCLUDED.home_team_id
            """, (
                vid, name, city, country, capacity, country_code,
                latitude, longitude, pitch_length_m, pitch_width_m,
                built_year, home_team_id
            ))
        saved_count += 1
    return saved_count

def harvest_venues(max_records=None):
    api = APIClient()
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    conn.autocommit = True

    total_processed = 0
    url = "/venues/"
    params = {"limit": 50, "offset": 0}
    
    while True:
        if max_records and total_processed >= max_records:
            break
        log.info(f"Fetching venues offset={params['offset']}")
        data = api.get(url, params=params)
        if not data or not data.get("results"):
            log.info("No more results or error fetching.")
            break
            
        results = data["results"]
        saved = save_venues(conn, results)
        total_processed += saved
        
        if not data.get("next"):
            break
            
        params["offset"] += params["limit"]

    log.info(f"Finished processing {total_processed} venues.")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Venues Harvester")
    parser.add_argument("--max", type=int, help="Max venues to harvest")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()
    harvest_venues(max_records=args.max)
