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
log = logging.getLogger("teams_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_deep_data(conn, tid, api):
    data_fixtures = api.get(f"/teams/{tid}/fixtures/")
    if data_fixtures and "results" in data_fixtures:
        for f in data_fixtures["results"]:
            is_home = (f.get('home_team_id') == tid)
            opponent_id = f.get('away_team_id') if is_home else f.get('home_team_id')
            opponent_name = f.get('away_team') if is_home else f.get('home_team')
            comp_name = str(f.get('league_id'))
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO team_fixtures (team_id, match_id, opponent_id, opponent_name, event_date, competition_name, is_home)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (tid, f.get('id'), opponent_id, opponent_name, f.get('event_date'), comp_name, is_home))

def save_teams(conn, api, teams, deep=False, ai_run=False):
    saved_count = 0
    for t in teams:
        tid = t["id"]
        name = t.get("name")
        short_name = t.get("short_name")
        country = t.get("country")
        venue_id = t.get("venue_id")
        
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO teams (id, name, short_name, country, venue_id)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    short_name = EXCLUDED.short_name,
                    country = EXCLUDED.country,
                    venue_id = EXCLUDED.venue_id
            """, (tid, name, short_name, country, venue_id))
            
        if deep:
            if not ai_run or saved_count % 100 == 0: log.info(f"Deep fetching for team {tid}...")
            save_deep_data(conn, tid, api)
            
        saved_count += 1
    return saved_count

def harvest_teams(only_league_id=None, max_records=None, deep=False, ai_run=False):
    api = APIClient()
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    conn.autocommit = True

    total_processed = 0

    if only_league_id:
        log.info(f"Finding teams in league {only_league_id} from local matches...")
        with conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT team_id FROM (
                    SELECT m.home_team_id AS team_id 
                    FROM matches m
                    JOIN seasons s ON m.season_id = s.id
                    WHERE s.league_id = %s
                    UNION
                    SELECT m.away_team_id AS team_id 
                    FROM matches m
                    JOIN seasons s ON m.season_id = s.id
                    WHERE s.league_id = %s
                ) AS t WHERE team_id IS NOT NULL
            """, (only_league_id, only_league_id))
            team_ids = [row[0] for row in cur.fetchall()]
        
        log.info(f"Found {len(team_ids)} teams in league {only_league_id}.")
        for team_id in team_ids:
            if max_records and total_processed >= max_records:
                break
            log.info(f"Fetching team {team_id}...")
            data = api.get(f"/teams/{team_id}/")
            if data and "id" in data:
                saved = save_teams(conn, api, [data], deep, ai_run)
                total_processed += saved
    else:
        url = "/teams/"
        params = {"limit": 50, "offset": 0}
        
        while True:
            if max_records and total_processed >= max_records:
                break
            log.info(f"Fetching teams offset={params['offset']}")
            data = api.get(url, params=params)
            if not data or not data.get("results"):
                log.info("No more results or error fetching.")
                break
                
            results = data["results"]
            saved = save_teams(conn, api, results, deep, ai_run)
            total_processed += saved
            
            if not data.get("next"):
                break
                
            params["offset"] += params["limit"]

    log.info(f"Finished processing {total_processed} teams.")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Teams Bulk Harvester")
    parser.add_argument("--league", type=int, help="Only harvest teams of a specific league ID")
    parser.add_argument("--max", type=int, help="Max teams to harvest")
    parser.add_argument("--deep", action="store_true", help="Deep fetch team fixtures")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()

    harvest_teams(only_league_id=args.league, max_records=args.max, deep=args.deep, ai_run=args.aiRun)
