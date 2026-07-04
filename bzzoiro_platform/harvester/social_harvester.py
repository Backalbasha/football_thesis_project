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
log = logging.getLogger("social_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_social_items(conn, items):
    saved_count = 0
    for item in items:
        sid = item["id"]
        type_ = item.get("type")
        url = item.get("url")
        text = item.get("text")
        title = item.get("title")
        thumbnail = item.get("thumbnail")
        account_handle = item.get("account", {}).get("handle") if item.get("account") else None
        account_name = item.get("account", {}).get("name") if item.get("account") else None
        published_at = item.get("published_at")
        
        linked = item.get("linked", {})
        linked_teams = json.dumps(linked.get("teams", []))
        linked_players = json.dumps(linked.get("players", []))
        linked_managers = json.dumps(linked.get("managers", []))
        linked_events = json.dumps(linked.get("events", []))

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO social_items (
                    id, type, url, text, title, thumbnail, account_handle, account_name,
                    published_at, linked_teams, linked_players, linked_managers, linked_events
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                ) ON CONFLICT (id) DO UPDATE SET
                    type = EXCLUDED.type,
                    url = EXCLUDED.url,
                    text = EXCLUDED.text,
                    title = EXCLUDED.title,
                    thumbnail = EXCLUDED.thumbnail,
                    account_handle = EXCLUDED.account_handle,
                    account_name = EXCLUDED.account_name,
                    published_at = EXCLUDED.published_at,
                    linked_teams = EXCLUDED.linked_teams,
                    linked_players = EXCLUDED.linked_players,
                    linked_managers = EXCLUDED.linked_managers,
                    linked_events = EXCLUDED.linked_events
            """, (
                sid, type_, url, text, title, thumbnail, account_handle, account_name,
                published_at, linked_teams, linked_players, linked_managers, linked_events
            ))
        saved_count += 1
    return saved_count

def harvest_social(max_records=None):
    api = APIClient()
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    conn.autocommit = True

    total_processed = 0
    url = "/social/"
    params = {"limit": 50, "offset": 0}
    
    while True:
        if max_records and total_processed >= max_records:
            break
        log.info(f"Fetching social items offset={params['offset']}")
        data = api.get(url, params=params)
        if not data or not data.get("results"):
            log.info("No more results or error fetching.")
            break
            
        results = data["results"]
        saved = save_social_items(conn, results)
        total_processed += saved
        
        if not data.get("next"):
            break
            
        params["offset"] += params["limit"]

    log.info(f"Finished processing {total_processed} social items.")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Social Harvester")
    parser.add_argument("--max", type=int, help="Max social items to harvest")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()
    harvest_social(max_records=args.max)
