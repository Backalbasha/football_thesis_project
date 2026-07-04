import sys
import os
import time
import requests
import logging
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from bzzoiro_platform.harvester.harvest_multithreading import Harvester, BASE_URL, HEADERS

LOG_FILE = Path(__file__).parent / "sync_upcoming.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger("sync_upcoming")

class UpcomingSync:
    def __init__(self):
        self.harvester = Harvester()
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def fetch_api(self, endpoint, params=None):
        url = f"{BASE_URL}{endpoint}"
        try:
            r = self.session.get(url, params=params, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            log.error(f"Failed to fetch {url}: {e}")
            return None

    def sync_upcoming(self):
        log.info("Starting upcoming matches sync...")
        now = datetime.utcnow()
        end = now + timedelta(days=2)
        
        data = self.fetch_api("/events/", params={
            "status": "notstarted",
            "date_from": now.isoformat() + "Z",
            "date_to": end.isoformat() + "Z",
            "limit": 1000
        })
        
        if data and "results" in data:
            matches = data["results"]
            log.info(f"Found {len(matches)} upcoming matches in the next 48 hours.")
            for m in matches:
                mid = m["id"]
                log.info(f"Syncing upcoming match: {mid} ({m.get('home_team')} vs {m.get('away_team')})")
                self.harvester.process_match(mid)

    def sync_finished(self):
        log.info("Starting recently finished matches sync...")
        now = datetime.utcnow()
        start = now - timedelta(days=5)
        
        data = self.fetch_api("/events/", params={
            "status": "finished",
            "date_from": start.isoformat() + "Z",
            "limit": 1000
        })
        
        if data and "results" in data:
            matches = data["results"]
            log.info(f"Found {len(matches)} recently finished matches.")
            for m in matches:
                mid = m["id"]
                log.info(f"Finalizing finished match: {mid}")
                self.harvester.process_match(mid)

    def sync_upcoming_odds(self):
        log.info("Starting upcoming ODDS sync...")
        url = "https://sports.bzzoiro.com/odds/api/events/?sport=football&status=upcoming"
        offset = 0
        limit = 50
        import psycopg2
        import json
        from bzzoiro_platform.db.config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASS
        
        try:
            conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS)
            conn.autocommit = True
            with conn.cursor() as cur:
                while True:
                    try:
                        r = requests.get(url, headers=HEADERS, params={"limit": limit, "offset": offset}, timeout=15)
                        r.raise_for_status()
                        data = r.json()
                    except Exception as e:
                        log.error(f"Failed to fetch odds api: {e}")
                        break
                        
                    events = data.get("events", []) or data.get("results", [])
                    if not events:
                        break
                        
                    for m in events:
                        mod_id = m.get("mod_id")
                        bsd_id = m.get("bsd_id")
                        sport = m.get("sport", "football")
                        ht = m.get("home_team")
                        at = m.get("away_team")
                        league = m.get("league")
                        kickoff = m.get("kickoff_utc")
                        status = m.get("status")
                        odds_json = json.dumps(m.get("odds", []))
                        
                        cur.execute("""
                            INSERT INTO events_odds (mod_id, bsd_id, sport, home_team, away_team, league, kickoff_utc, status, odds, fetched_at)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                            ON CONFLICT (mod_id) DO UPDATE SET
                                status = EXCLUDED.status,
                                odds = EXCLUDED.odds,
                                fetched_at = NOW()
                        """, (mod_id, bsd_id, sport, ht, at, league, kickoff, status, odds_json))
                    
                    if len(events) < limit:
                        break
                    offset += limit
            conn.close()
        except Exception as e:
            log.error(f"Database error in sync_upcoming_odds: {e}")

    def run_loop(self):
        while True:
            try:
                self.sync_upcoming()
                self.sync_finished()
                self.sync_upcoming_odds()
            except Exception as e:
                log.error(f"Exception during sync loop: {e}")
            
            log.info("Sleeping for 1 hour before next sync...")
            time.sleep(3600)

if __name__ == "__main__":
    if "--run-once" in sys.argv:
        sync = UpcomingSync()
        sync.sync_upcoming()
        sync.sync_finished()
        sync.sync_upcoming_odds()
    else:
        UpcomingSync().run_loop()
