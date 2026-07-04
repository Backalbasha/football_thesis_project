import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
import logging
import psycopg2

from db.config import DB_HOST, DB_PORT, DB_USER, DB_PASS, DB_NAME
from harvester.harvest import APIClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("players_harvester")

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def save_deep_data(conn, pid, api):
    data_transfers = api.get(f"/players/{pid}/transfers/")
    if data_transfers and "transfers" in data_transfers:
        for t in data_transfers["transfers"]:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO player_transfers (player_id, transfer_date, from_team_id, from_team_name, to_team_id, to_team_name, type, fee)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (pid, t.get('transfer_date'), t.get('from_team_id'), t.get('from_team_name'), t.get('to_team_id'), t.get('to_team_name'), str(t.get('transfer_type')), t.get('fee_description')))
    
    data_career = api.get(f"/players/{pid}/career/")
    if data_career and "seasons" in data_career:
        for c in data_career["seasons"]:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO player_career_stats (player_id, season, team_id, team_name, competition_name, matches, goals, assists, yellow_cards, red_cards)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (pid, str(c.get('season_id')), c.get('team_id'), None, str(c.get('league_id')), c.get('matches'), c.get('goals'), c.get('assists'), None, None))
                
    data_nt = api.get(f"/players/{pid}/national-team/")
    if data_nt and data_nt.get("national_team_id"):
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO player_national_team (player_id, national_team_id, national_team_name, caps, goals, debut_date)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (player_id, national_team_id) DO UPDATE SET
                    caps = EXCLUDED.caps, goals = EXCLUDED.goals, debut_date = EXCLUDED.debut_date
            """, (pid, data_nt.get('national_team_id'), data_nt.get('national_team_name'), data_nt.get('caps'), data_nt.get('goals'), data_nt.get('last_appearance')))

def save_players(conn, api, players, deep=False, ai_run=False, skip_existing=False):
    saved_count = 0
    for p in players:
        pid = p["id"]
        
        if skip_existing:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM players WHERE id = %s", (pid,))
                if cur.fetchone():
                    continue
        name = p.get("name")
        short_name = p.get("short_name")
        nationality = p.get("nationality")
        position = p.get("position")
        specific_position = p.get("specific_position")
        team_id = p.get("current_team_id")
        national_team_id = p.get("national_team_id")
        date_of_birth = p.get("date_of_birth")
        height_cm = p.get("height_cm")
        weight_kg = p.get("weight_kg")
        preferred_foot = p.get("preferred_foot")
        current_jersey_number = p.get("jersey_number")
        market_value_eur = p.get("market_value_eur")
        rating = p.get("rating")
        potential = p.get("potential")

        attrs = p.get("attributes") or {}
        attr_attacking = attrs.get("attacking")
        attr_technical = attrs.get("technical")
        attr_tactical = attrs.get("tactical")
        attr_defending = attrs.get("defending")
        attr_creativity = attrs.get("creativity")

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO players (
                    id, name, short_name, nationality, position, specific_position,
                    team_id, national_team_id, date_of_birth, height_cm, weight_kg, preferred_foot,
                    current_jersey_number, market_value_eur, rating, potential,
                    attr_attacking, attr_technical, attr_tactical, attr_defending, attr_creativity
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                ) ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    short_name = EXCLUDED.short_name,
                    nationality = EXCLUDED.nationality,
                    position = EXCLUDED.position,
                    specific_position = EXCLUDED.specific_position,
                    team_id = EXCLUDED.team_id,
                    national_team_id = EXCLUDED.national_team_id,
                    date_of_birth = EXCLUDED.date_of_birth,
                    height_cm = EXCLUDED.height_cm,
                    weight_kg = EXCLUDED.weight_kg,
                    preferred_foot = EXCLUDED.preferred_foot,
                    current_jersey_number = EXCLUDED.current_jersey_number,
                    market_value_eur = EXCLUDED.market_value_eur,
                    rating = EXCLUDED.rating,
                    potential = EXCLUDED.potential,
                    attr_attacking = EXCLUDED.attr_attacking,
                    attr_technical = EXCLUDED.attr_technical,
                    attr_tactical = EXCLUDED.attr_tactical,
                    attr_defending = EXCLUDED.attr_defending,
                    attr_creativity = EXCLUDED.attr_creativity
            """, (
                pid, name, short_name, nationality, position, specific_position,
                team_id, national_team_id, date_of_birth, height_cm, weight_kg, preferred_foot,
                current_jersey_number, market_value_eur, rating, potential,
                attr_attacking, attr_technical, attr_tactical, attr_defending, attr_creativity
            ))
        
        if deep:
            if not ai_run or saved_count % 100 == 0: log.info(f"Deep fetching for player {pid}...")
            save_deep_data(conn, pid, api)
            
        saved_count += 1
    return saved_count

def harvest_players(only_league_id=None, max_records=None, deep=False, ai_run=False, start_offset=0, skip_existing=False):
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
            log.info(f"Fetching players for team {team_id}...")
            
            url = "/players/"
            params = {"team_id": team_id, "limit": 50, "offset": 0}
            
            while True:
                if max_records and total_processed >= max_records:
                    break
                data = api.get(url, params=params)
                if not data or not data.get("results"):
                    break
                    
                results = data["results"]
                saved = save_players(conn, api, results, deep, ai_run, skip_existing)
                total_processed += saved
                
                if not data.get("next"):
                    break
                params["offset"] += params["limit"]
    else:
        url = "/players/"
        params = {"limit": 50, "offset": start_offset}
        
        while True:
            if max_records and total_processed >= max_records:
                break
            log.info(f"Fetching players offset={params['offset']}")
            data = api.get(url, params=params)
            if not data or not data.get("results"):
                log.info("No more results or error fetching.")
                break
                
            results = data["results"]
            saved = save_players(conn, api, results, deep, ai_run, skip_existing)
            total_processed += saved
            
            if not data.get("next"):
                break
                
            params["offset"] += params["limit"]

    log.info(f"Finished processing {total_processed} players.")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Players Bulk Harvester")
    parser.add_argument("--league", type=int, help="Only harvest players of teams in a specific league ID")
    parser.add_argument("--max", type=int, help="Max players to harvest")
    parser.add_argument("--deep", action="store_true", help="Deep fetch transfers, career, national team")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    parser.add_argument('--start-offset', type=int, default=0, help='Initial pagination offset')
    parser.add_argument('--skip-existing', action='store_true', help='Skip processing if player already exists in DB')
    args = parser.parse_args()

    harvest_players(only_league_id=args.league, max_records=args.max, deep=args.deep, ai_run=args.aiRun, start_offset=args.start_offset, skip_existing=args.skip_existing)
