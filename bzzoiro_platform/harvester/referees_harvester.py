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
log = logging.getLogger("referees_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_deep_data(conn, ref_id, api):
    data_matches = api.get(f"/referees/{ref_id}/matches/")
    if data_matches and "results" in data_matches:
        for m in data_matches["results"]:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO referee_matches (referee_id, match_id, home_team, away_team, event_date, yellow_cards, red_cards)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (ref_id, m.get('id'), m.get('home_team'), m.get('away_team'), m.get('event_date'), m.get('yellow_cards'), m.get('red_cards')))

def save_referees(conn, api, referees, deep=False, ai_run=False):
    saved_count = 0
    for r in referees:
        rid = r["id"]
        name = r.get("name")
        country = r.get("country")
        birthdate = r.get("birthdate")
        matches_officiated = r.get("matches", 0)
        total_yellow_cards = r.get("total_yellow_cards", 0)
        total_red_cards = r.get("total_red_cards", 0)
        yellow_per_game = r.get("avg_yellow_per_match")
        red_per_game = r.get("avg_red_per_match")
        avg_goals_per_match = r.get("avg_goals_per_match")
        avg_fouls_per_match = r.get("avg_fouls_per_match")
        career_games = r.get("career_games")
        career_yellow_cards = r.get("career_yellow_cards")
        career_red_cards = r.get("career_red_cards")

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO referees (
                    id, name, country, birthdate, matches_officiated,
                    total_yellow_cards, total_red_cards, yellow_per_game, red_per_game,
                    avg_goals_per_match, avg_fouls_per_match, career_games,
                    career_yellow_cards, career_red_cards
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s
                ) ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    country = EXCLUDED.country,
                    birthdate = EXCLUDED.birthdate,
                    matches_officiated = EXCLUDED.matches_officiated,
                    total_yellow_cards = EXCLUDED.total_yellow_cards,
                    total_red_cards = EXCLUDED.total_red_cards,
                    yellow_per_game = EXCLUDED.yellow_per_game,
                    red_per_game = EXCLUDED.red_per_game,
                    avg_goals_per_match = EXCLUDED.avg_goals_per_match,
                    avg_fouls_per_match = EXCLUDED.avg_fouls_per_match,
                    career_games = EXCLUDED.career_games,
                    career_yellow_cards = EXCLUDED.career_yellow_cards,
                    career_red_cards = EXCLUDED.career_red_cards
            """, (
                rid, name, country, birthdate, matches_officiated,
                total_yellow_cards, total_red_cards, yellow_per_game, red_per_game,
                avg_goals_per_match, avg_fouls_per_match, career_games,
                career_yellow_cards, career_red_cards
            ))
            
        if deep:
            if not ai_run or saved_count % 100 == 0: log.info(f"Deep fetching for referee {rid}...")
            save_deep_data(conn, rid, api)
            
        saved_count += 1
    return saved_count

def harvest_referees(only_league_id=None, max_records=None, deep=False, ai_run=False):
    api = APIClient()
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        dbname=DB_NAME
    )
    conn.autocommit = True

    total_processed = 0

    if only_league_id:
        log.info(f"Finding referees in league {only_league_id} from local matches...")
        with conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT referee_id 
                FROM matches m
                JOIN seasons s ON m.season_id = s.id
                WHERE s.league_id = %s AND referee_id IS NOT NULL
            """, (only_league_id,))
            ref_ids = [row[0] for row in cur.fetchall()]
        
        log.info(f"Found {len(ref_ids)} referees in league {only_league_id}.")
        
        for ref_id in ref_ids:
            if max_records and total_processed >= max_records:
                break
            log.info(f"Fetching referee {ref_id}...")
            data = api.get(f"/referees/{ref_id}/")
            if data and "id" in data:
                saved = save_referees(conn, api, [data], deep, ai_run)
                total_processed += saved
    else:
        url = "/referees/"
        params = {"limit": 50, "offset": 0}
        
        while True:
            if max_records and total_processed >= max_records:
                break
            log.info(f"Fetching referees offset={params['offset']}")
            data = api.get(url, params=params)
            if not data or not data.get("results"):
                log.info("No more results or error fetching.")
                break
                
            results = data["results"]
            saved = save_referees(conn, api, results, deep, ai_run)
            total_processed += saved
            
            if not data.get("next"):
                break
                
            params["offset"] += params["limit"]

    log.info(f"Finished processing {total_processed} referees.")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Referees Bulk Harvester")
    parser.add_argument("--league", type=int, help="Only harvest referees of matches in a specific league ID")
    parser.add_argument("--max", type=int, help="Max referees to harvest")
    parser.add_argument("--deep", action="store_true", help="Deep fetch matches for referees")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()

    harvest_referees(only_league_id=args.league, max_records=args.max, deep=args.deep, ai_run=args.aiRun)
