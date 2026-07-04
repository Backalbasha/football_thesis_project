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
log = logging.getLogger("coaches_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_deep_data(conn, mid, api):
    data_career = api.get(f"/managers/{mid}/career/")
    if data_career and "tenures" in data_career:
        for c in data_career["tenures"]:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO manager_career (manager_id, team_id, team_name, start_date, end_date, matches, trophies)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (mid, c.get('team_id'), c.get('team_name'), c.get('date_from'), c.get('date_to'), c.get('matches'), c.get('trophies')))
                
    data_matches = api.get(f"/managers/{mid}/matches/")
    if data_matches and "results" in data_matches:
        for m in data_matches["results"]:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO manager_matches (manager_id, match_id, team_name, opponent_name, event_date, result, score)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (mid, m.get('id'), m.get('team_name'), m.get('opponent_name'), m.get('event_date'), m.get('result'), f"{m.get('home_score', '')}-{m.get('away_score', '')}"))

def save_managers(conn, api, managers, deep=False, ai_run=False):
    saved_count = 0
    for m in managers:
        mid = m["id"]
        name = m.get("name")
        short_name = m.get("short_name")
        country = m.get("country")
        tactical_profile = m.get("tactical_profile")
        preferred_formation = m.get("preferred_formation")
        current_team_id = m.get("current_team_id")
        matches_total = m.get("matches_total")
        wins = m.get("wins")
        draws = m.get("draws")
        losses = m.get("losses")
        win_pct = m.get("win_pct")
        avg_goals_scored = m.get("avg_goals_scored")
        avg_goals_conceded = m.get("avg_goals_conceded")
        avg_possession = m.get("avg_possession")
        clean_sheet_pct = m.get("clean_sheet_pct")
        btts_pct = m.get("btts_pct")
        over_25_pct = m.get("over_25_pct")
        stats_updated_at = m.get("stats_updated_at")

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO coaches (
                    id, name, short_name, country, tactical_profile, preferred_formation,
                    current_team_id, matches_total, wins, draws, losses, win_pct,
                    avg_goals_scored, avg_goals_conceded, avg_possession, clean_sheet_pct,
                    btts_pct, over_25_pct, stats_updated_at
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s
                ) ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    short_name = EXCLUDED.short_name,
                    country = EXCLUDED.country,
                    tactical_profile = EXCLUDED.tactical_profile,
                    preferred_formation = EXCLUDED.preferred_formation,
                    current_team_id = EXCLUDED.current_team_id,
                    matches_total = EXCLUDED.matches_total,
                    wins = EXCLUDED.wins,
                    draws = EXCLUDED.draws,
                    losses = EXCLUDED.losses,
                    win_pct = EXCLUDED.win_pct,
                    avg_goals_scored = EXCLUDED.avg_goals_scored,
                    avg_goals_conceded = EXCLUDED.avg_goals_conceded,
                    avg_possession = EXCLUDED.avg_possession,
                    clean_sheet_pct = EXCLUDED.clean_sheet_pct,
                    btts_pct = EXCLUDED.btts_pct,
                    over_25_pct = EXCLUDED.over_25_pct,
                    stats_updated_at = EXCLUDED.stats_updated_at
            """, (
                mid, name, short_name, country, tactical_profile, preferred_formation,
                current_team_id, matches_total, wins, draws, losses, win_pct,
                avg_goals_scored, avg_goals_conceded, avg_possession, clean_sheet_pct,
                btts_pct, over_25_pct, stats_updated_at
            ))
            
        if deep:
            if not ai_run or saved_count % 100 == 0: log.info(f"Deep fetching for manager {mid}...")
            save_deep_data(conn, mid, api)
            
        saved_count += 1
    return saved_count

def harvest_coaches(only_league_id=None, max_records=None, deep=False, ai_run=False):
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
            log.info(f"Fetching manager for team {team_id}...")
            data = api.get("/managers/", params={"team_id": team_id})
            if data and data.get("results"):
                saved = save_managers(conn, api, data["results"], deep)
                total_processed += saved
    else:
        url = "/managers/"
        params = {"limit": 50, "offset": 0}
        
        while True:
            if max_records and total_processed >= max_records:
                break
            log.info(f"Fetching coaches offset={params['offset']}")
            data = api.get(url, params=params)
            if not data or not data.get("results"):
                log.info("No more results or error fetching.")
                break
                
            results = data["results"]
            saved = save_managers(conn, api, results, deep, ai_run)
            total_processed += saved
            
            if not data.get("next"):
                break
                
            params["offset"] += params["limit"]

    log.info(f"Finished processing {total_processed} coaches.")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Coaches Bulk Harvester")
    parser.add_argument("--league", type=int, help="Only harvest coaches of teams in a specific league ID")
    parser.add_argument("--max", type=int, help="Max coaches to harvest")
    parser.add_argument("--deep", action="store_true", help="Deep fetch career and matches")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()

    harvest_coaches(only_league_id=args.league, max_records=args.max, deep=args.deep, ai_run=args.aiRun)
