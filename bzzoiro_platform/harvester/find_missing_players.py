import sys
import os
import psycopg2
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harvester.harvest import APIClient
from harvester.players_harvester import save_players, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASS
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def find_and_harvest_missing():
    api = APIClient()
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    conn.autocommit = True

    with conn.cursor() as cur:
        cur.execute("SELECT id FROM players")
        existing_ids = {row[0] for row in cur.fetchall()}
    
    log.info(f"Loaded {len(existing_ids)} existing player IDs from database.")

    offset = 0
    limit = 50
    missing_players = []

    log.info("Paginating through API to find missing players...")
    while True:
        url = "/players/"
        params = {"limit": limit, "offset": offset}
        data = api.get(url, params=params)
        
        if not data or not data.get("results"):
            break
            
        for p in data["results"]:
            if p["id"] not in existing_ids:
                missing_players.append(p)
                
        if not data.get("next"):
            break
            
        offset += limit
        
        if offset % 5000 == 0:
            log.info(f"Scanned {offset} players... Found {len(missing_players)} missing so far.")

    log.info(f"Done scanning. Found {len(missing_players)} missing players in total!")

    if missing_players:
        log.info("Harvesting the missing players now with deep fetch...")
        saved = save_players(conn, api, missing_players, deep=True, ai_run=True, skip_existing=False)
        log.info(f"Successfully harvested {saved} missing players!")
    else:
        log.info("No missing players to harvest.")

    conn.close()

if __name__ == "__main__":
    find_and_harvest_missing()
