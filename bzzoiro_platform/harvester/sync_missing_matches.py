import sys
import os
import time
import logging
import requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from bzzoiro_platform.harvester.harvest_multithreading import Harvester, BASE_URL, HEADERS
import psycopg2
from bzzoiro_platform.db.config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASS

LOG_FILE = Path(__file__).parent / "sync_missing.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger("sync_missing")

def get_local_match_ids():
    log.info("Fetching local match IDs...")
    conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS)
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM matches")
        local_ids = {row[0] for row in cur.fetchall()}
    conn.close()
    log.info(f"Found {len(local_ids)} matches in local database.")
    return local_ids

def get_missing_ids(local_ids):
    log.info("Scanning API for missing matches...")
    missing_ids = []
    offset = 0
    limit = 200
    session = requests.Session()
    session.headers.update(HEADERS)

    while True:
        try:
            r = session.get(f"{BASE_URL}/events/", params={"limit": limit, "offset": offset}, timeout=15)
            r.raise_for_status()
            data = r.json()
            results = data.get("results", [])
            
            if not results:
                break
                
            for m in results:
                if m["id"] not in local_ids and m.get("status") == "finished":
                    missing_ids.append(m["id"])
            
            offset += limit
            log.info(f"Scanned offset {offset}... Found {len(missing_ids)} missing so far.")
            
            if not data.get("next"):
                break
        except Exception as e:
            log.error(f"Error fetching API at offset {offset}: {e}")
            time.sleep(5)
            
    return missing_ids

def process_single(mid):
    try:
        harvester = Harvester()
        match_data = requests.get(f"{BASE_URL}/events/{mid}/", headers=HEADERS).json()
        if match_data and match_data.get("league_id"):
            league_id = match_data["league_id"]
            league_data = requests.get(f"{BASE_URL}/leagues/{league_id}/", headers=HEADERS).json()
            if league_data:
                harvester.db.upsert_league(league_data)
                
        if match_data and match_data.get("season_id"):
            seasons_resp = requests.get(f"{BASE_URL}/leagues/{league_id}/seasons/", headers=HEADERS).json()
            if isinstance(seasons_resp, dict) and "seasons" in seasons_resp:
                for s in seasons_resp["seasons"]:
                    if s["id"] == match_data["season_id"]:
                        harvester.db.upsert_season(s, league_id)
                        break
                
        harvester.process_match(mid)
        return True
    except Exception as e:
        log.error(f"Failed to harvest missing match {mid}: {e}")
        return False

def main():
    local_ids = get_local_match_ids()
    missing_ids = get_missing_ids(local_ids)
    
    if not missing_ids:
        log.info("No missing matches found! Database is fully synced.")
        return
        
    log.info(f"Found exactly {len(missing_ids)} missing matches. Starting harvest...")
    
    success_count = 0
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {executor.submit(process_single, mid): mid for mid in missing_ids}
        for i, future in enumerate(as_completed(futures)):
            if future.result():
                success_count += 1
            if (i + 1) % 50 == 0:
                log.info(f"Progress: {i + 1}/{len(missing_ids)} missing matches processed.")
                
    log.info(f"Finished! Successfully harvested {success_count} missing matches.")

if __name__ == "__main__":
    main()
