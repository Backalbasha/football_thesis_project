import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from bzzoiro_platform.api.database import engine
from sqlalchemy import text

def create_views():
    views_sql = """
    -- 1. Matches View (Flattened)
    DROP VIEW IF EXISTS v_ai_matches CASCADE;
    CREATE OR REPLACE VIEW v_ai_matches AS
    SELECT 
        m.id AS match_id,
        m.event_date,
        m.status,
        m.home_score,
        m.away_score,
        ht.name AS home_team,
        at.name AS away_team,
        l.name AS league_name,
        s.name AS season_name,
        m.round_name
    FROM matches m
    JOIN teams ht ON m.home_team_id = ht.id
    JOIN teams at ON m.away_team_id = at.id
    LEFT JOIN leagues l ON m.league_id = l.id
    LEFT JOIN seasons s ON m.season_id = s.id;

    -- 2. Player Stats View (Flattened)
    DROP VIEW IF EXISTS v_ai_player_stats CASCADE;
    CREATE OR REPLACE VIEW v_ai_player_stats AS
    SELECT 
        m.id AS match_id,
        m.event_date,
        ht.name AS home_team,
        at.name AS away_team,
        p.name AS player_name,
        p.date_of_birth,
        p.nationality,
        p.market_value_eur,
        p.position,
        m.status,
        ml.is_starter,
        pp.goals,
        pp.assists,
        pp.rating
    FROM match_lineups ml
    JOIN players p ON ml.player_name = p.name
    JOIN matches m ON ml.match_id = m.id
    JOIN teams ht ON m.home_team_id = ht.id
    JOIN teams at ON m.away_team_id = at.id
    LEFT JOIN player_performance pp ON pp.match_id = m.id AND pp.player_id = p.id;

    -- 3. Match Events View (Flattened)
    DROP VIEW IF EXISTS v_ai_match_events CASCADE;
    CREATE OR REPLACE VIEW v_ai_match_events AS
    SELECT 
        m.id AS match_id,
        m.event_date,
        ht.name AS home_team,
        at.name AS away_team,
        me.type AS event_type,
        me.minute,
        me.description,
        p.name AS player_name,
        t.name AS event_team_name
    FROM match_events me
    JOIN matches m ON me.match_id = m.id
    JOIN teams ht ON m.home_team_id = ht.id
    JOIN teams at ON m.away_team_id = at.id
    LEFT JOIN players p ON me.player_id = p.id
    LEFT JOIN teams t ON me.team_id = t.id;

    -- 4. Player Transfers View (Flattened)
    DROP VIEW IF EXISTS v_ai_player_transfers CASCADE;
    CREATE OR REPLACE VIEW v_ai_player_transfers AS
    SELECT 
        p.name AS player_name,
        p.date_of_birth,
        p.nationality,
        pt.transfer_date,
        pt.from_team_name,
        pt.to_team_name,
        pt.fee,
        pt.type AS transfer_type
    FROM player_transfers pt
    JOIN players p ON pt.player_id = p.id;

    -- 5. Player Career Stats View (Flattened)
    DROP VIEW IF EXISTS v_ai_player_career_stats CASCADE;
    CREATE OR REPLACE VIEW v_ai_player_career_stats AS
    SELECT 
        p.name AS player_name,
        p.date_of_birth,
        p.nationality,
        pcs.season,
        pcs.team_name,
        pcs.competition_name,
        pcs.matches,
        pcs.goals,
        pcs.assists,
        pcs.yellow_cards,
        pcs.red_cards
    FROM player_career_stats pcs
    JOIN players p ON pcs.player_id = p.id;
    """

    with engine.begin() as conn:
        conn.execute(text(views_sql))
        print("Successfully created all 3 AI Views!")

if __name__ == "__main__":
    create_views()
