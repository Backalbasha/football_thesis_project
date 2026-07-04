"""
Profile Harvester: Fetches missing team and player details from sports.bzzoiro API.
Enriches basic stubs created by the main match harvester.

Run: py harvester/profile_harvester.py --type players --max 50
  or: py harvester/profile_harvester.py --type teams
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
import argparse
import logging
from pathlib import Path
import psycopg2

from db.config import DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME
from harvester.harvest import APIClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
log = logging.getLogger("profile_harvester")

class ProfileHarvester:
    def __init__(self):
        self.api = APIClient()
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASS,
            dbname=DB_NAME
        )
        self.conn.autocommit = True

    def harvest_teams(self, max_records=None):
        with self.conn.cursor() as cur:
            cur.execute("SELECT id, name FROM teams WHERE short_name IS NULL")
            teams = cur.fetchall()

        if not teams:
            log.info("No teams found missing profile details.")
            return

        log.info(f"Found {len(teams)} teams missing profile details.")
        
        count = 0
        for tid, tname in teams:
            log.info(f"Fetching profile for team: {tname} (ID: {tid})")
            data = self.api.get(f"/teams/{tid}/")
            if not data:
                with self.conn.cursor() as cur:
                    cur.execute("UPDATE teams SET short_name = 'Unknown' WHERE id = %s", (tid,))
                continue
                
            foundation = data.get("foundation_year")
            logo = data.get("logo")
            short_name = data.get("short_name") or "Unknown"
            country = data.get("country")
            venue_id = data.get("venue_id")
            
            if foundation is None:
                foundation = -1
                
            with self.conn.cursor() as cur:
                cur.execute("""
                    UPDATE teams 
                    SET foundation_year = %s, logo_url = %s,
                        short_name = %s, country = %s, venue_id = %s
                    WHERE id = %s
                """, (foundation, logo, short_name, country, venue_id, tid))
                
            count += 1
            if max_records and count >= max_records:
                log.info(f"Reached max records ({max_records}). Stopping teams harvest.")
                break
                
        log.info(f"Finished updating {count} teams.")

    def harvest_players(self, max_records=None):
        with self.conn.cursor() as cur:
            cur.execute("SELECT id, name FROM players WHERE date_of_birth IS NULL")
            players = cur.fetchall()

        if not players:
            log.info("No players found missing profile details.")
            return

        log.info(f"Found {len(players)} players missing profile details.")
        
        count = 0
        for pid, pname in players:
            log.info(f"Fetching profile for player: {pname} (ID: {pid})")
            data = self.api.get(f"/players/{pid}/")
            if not data:
                continue
                
            height = data.get("height_cm")
            weight = data.get("weight_kg")
            foot = data.get("preferred_foot")
            dob = data.get("date_of_birth")
            nat = data.get("nationality")
            
            if height is None:
                height = -1
            if weight is None:
                weight = -1
            if not foot:
                foot = "Unknown"
            if not dob:
                dob = "1900-01-01"
            if not nat:
                nat = "Unknown"
                
            with self.conn.cursor() as cur:
                cur.execute("""
                    UPDATE players 
                    SET height_cm = %s, weight_kg = %s, preferred_foot = %s,
                        date_of_birth = %s, nationality = %s
                    WHERE id = %s
                """, (height, weight, foot, dob, nat, pid))
                
            count += 1
            if max_records and count >= max_records:
                log.info(f"Reached max records ({max_records}). Stopping players harvest.")
                break
                
        log.info(f"Finished updating {count} players.")

    def harvest_coaches(self, max_records=None):
        with self.conn.cursor() as cur:
            cur.execute("SELECT id, name FROM coaches WHERE country IS NULL")
            coaches = cur.fetchall()

        if not coaches:
            log.info("No coaches found missing profile details.")
            return

        log.info(f"Found {len(coaches)} coaches missing profile details.")
        
        count = 0
        for cid, cname in coaches:
            log.info(f"Fetching profile for coach: {cname} (ID: {cid})")
            data = self.api.get(f"/managers/{cid}/")
            if not data:
                with self.conn.cursor() as cur:
                    cur.execute("UPDATE coaches SET country = 'Unknown' WHERE id = %s", (cid,))
                continue
                
            real_name = data.get("name") or cname
            country = data.get("country") or "Unknown"
            
            with self.conn.cursor() as cur:
                cur.execute("""
                    UPDATE coaches 
                    SET name = %s, country = %s
                    WHERE id = %s
                """, (real_name, country, cid))
                
            count += 1
            if max_records and count >= max_records:
                log.info(f"Reached max records ({max_records}). Stopping coaches harvest.")
                break
                
        log.info(f"Finished updating {count} coaches.")

    def harvest_venues(self, max_records=None):
        with self.conn.cursor() as cur:
            cur.execute("SELECT id, name FROM venues WHERE city IS NULL")
            venues = cur.fetchall()

        if not venues:
            log.info("No venues found missing profile details.")
            return

        log.info(f"Found {len(venues)} venues missing profile details.")
        
        count = 0
        for vid, vname in venues:
            log.info(f"Fetching profile for venue: {vname} (ID: {vid})")
            data = self.api.get(f"/venues/{vid}/")
            if not data:
                with self.conn.cursor() as cur:
                    cur.execute("UPDATE venues SET city = 'Unknown' WHERE id = %s", (vid,))
                continue
                
            real_name = data.get("name") or vname
            city = data.get("city") or "Unknown"
            country = data.get("country")
            capacity = data.get("capacity")
            
            with self.conn.cursor() as cur:
                cur.execute("""
                    UPDATE venues 
                    SET name = %s, city = %s, country = %s, capacity = %s
                    WHERE id = %s
                """, (real_name, city, country, capacity, vid))
                
            count += 1
            if max_records and count >= max_records:
                log.info(f"Reached max records ({max_records}). Stopping venues harvest.")
                break
                
        log.info(f"Finished updating {count} venues.")

    def harvest_referees(self, max_records=None):
        with self.conn.cursor() as cur:
            cur.execute("SELECT id, name FROM referees WHERE country IS NULL")
            referees = cur.fetchall()

        if not referees:
            log.info("No referees found missing profile details.")
            return

        log.info(f"Found {len(referees)} referees missing profile details.")
        
        count = 0
        for rid, rname in referees:
            log.info(f"Fetching profile for referee: {rname} (ID: {rid})")
            data = self.api.get(f"/referees/{rid}/")
            if not data:
                with self.conn.cursor() as cur:
                    cur.execute("UPDATE referees SET country = 'Unknown' WHERE id = %s", (rid,))
                continue
                
            real_name = data.get("name") or rname
            country = data.get("country") or "Unknown"
            yellow = data.get("avg_yellow_per_match")
            red = data.get("avg_red_per_match")
            
            with self.conn.cursor() as cur:
                cur.execute("""
                    UPDATE referees 
                    SET name = %s, country = %s, yellow_per_game = %s, red_per_game = %s
                    WHERE id = %s
                """, (real_name, country, yellow, red, rid))
                
            count += 1
            if max_records and count >= max_records:
                log.info(f"Reached max records ({max_records}). Stopping referees harvest.")
                break
                
        log.info(f"Finished updating {count} referees.")

    def close(self):
        self.conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Football Profile Harvester")
    parser.add_argument("--type", choices=["teams", "players", "coaches", "venues", "referees", "all"], default="all", help="What to harvest")
    parser.add_argument("--max", type=int, help="Max records to process per type")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()

    h = ProfileHarvester()
    
    if args.type in ["teams", "all"]:
        h.harvest_teams(max_records=args.max)
        
    if args.type in ["players", "all"]:
        h.harvest_players(max_records=args.max)
        
    if args.type in ["coaches", "all"]:
        h.harvest_coaches(max_records=args.max)

    if args.type in ["venues", "all"]:
        h.harvest_venues(max_records=args.max)

    if args.type in ["referees", "all"]:
        h.harvest_referees(max_records=args.max)
        
    h.close()
