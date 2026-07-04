"""
Players router – player profile, career stats, transfers, national team, match-by-match stats.
"""

from fastapi import APIRouter, HTTPException
from ..database import query
import requests

router = APIRouter()

import os
from dotenv import load_dotenv

load_dotenv()

BASE_URL  = "https://sports.bzzoiro.com/api/v2"
API_TOKEN = os.getenv("BZZOIRO_API_KEY", "")
HEADERS   = {"Authorization": f"Token {API_TOKEN}"}

def _api_get(endpoint, params=None):
    url = f"{BASE_URL}{endpoint}"
    if not url.endswith("/"):
        url += "/"
    try:
        r = requests.get(url, headers=HEADERS, params=params, timeout=8)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


@router.get("/")
def list_players(search: str = None, team_id: int = None, limit: int = 50):
    """Search/list players."""
    where, params = [], {"limit": limit}

    if search:
        where.append("LOWER(p.name) LIKE LOWER(:q)")
        params["q"] = f"%{search}%"
    if team_id:
        where.append("p.team_id = :tid")
        params["tid"] = team_id

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    rows = query(f"""
        SELECT p.*, t.name AS team_name
        FROM players p
        LEFT JOIN teams t ON t.id = p.team_id
        {where_sql}
        ORDER BY p.name
        LIMIT :limit
    """, params)
    return {"players": rows, "count": len(rows)}


@router.get("/{player_id}")
def get_player(player_id: int):
    """
    Player profile with:
      - aggregated career totals (from player_performance)
      - recent 10 match performances
      - season-by-season career stats (player_career_stats)
      - transfer history (player_transfers)
      - national team record (player_national_team)
    """
    player = query("""
        SELECT p.*, t.name AS team_name
        FROM players p
        LEFT JOIN teams t ON t.id = p.team_id
        WHERE p.id = :pid
    """, {"pid": player_id})

    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    career = query("""
        SELECT
            COUNT(*) AS matches,
            SUM(goals) AS goals,
            SUM(assists) AS assists,
            SUM(total_shots) AS shots,
            SUM(shots_on_target) AS shots_on_target,
            ROUND(AVG(rating)::numeric, 2) AS avg_rating,
            SUM(expected_goals) AS total_xg,
            SUM(tackles) AS tackles,
            SUM(interceptions) AS interceptions
        FROM player_performance
        WHERE player_id = :pid
    """, {"pid": player_id})

    recent = query("""
        SELECT
            pp.*,
            m.id AS match_id,
            m.event_date,
            m.home_score, m.away_score,
            m.home_team_id, m.away_team_id,
            ht.name AS home_team,
            at.name AS away_team
        FROM player_performance pp
        JOIN matches m ON m.id = pp.match_id
        JOIN teams ht ON ht.id = m.home_team_id
        JOIN teams at ON at.id = m.away_team_id
        WHERE pp.player_id = :pid
        ORDER BY m.event_date DESC
        LIMIT 10
    """, {"pid": player_id})

    career_stats = query("""
        SELECT 
            pcs.*,
            COALESCE(s.name, s.year, pcs.season) AS season,
            COALESCE(t.name, pcs.team_name) AS team_name,
            COALESCE(l.name, pcs.competition_name) AS competition_name
        FROM player_career_stats pcs
        LEFT JOIN seasons s ON s.id::text = pcs.season
        LEFT JOIN teams t ON t.id = pcs.team_id
        LEFT JOIN leagues l ON l.id::text = pcs.competition_name
        WHERE pcs.player_id = :pid
        ORDER BY pcs.season DESC NULLS LAST
    """, {"pid": player_id})

    transfers = query("""
        SELECT *
        FROM player_transfers
        WHERE player_id = :pid
        ORDER BY transfer_date DESC NULLS LAST
    """, {"pid": player_id})

    national_team = query("""
        SELECT 
            pnt.*,
            COALESCE(t.name, pnt.national_team_name) AS national_team_name,
            (
                SELECT MAX(m.event_date)
                FROM player_performance pp2
                JOIN matches m ON m.id = pp2.match_id
                WHERE pp2.player_id = pnt.player_id
                  AND (
                    m.home_team_id = pnt.national_team_id
                    OR m.away_team_id = pnt.national_team_id
                  )
            ) AS last_appearance_date
        FROM player_national_team pnt
        LEFT JOIN teams t ON t.id = pnt.national_team_id
        WHERE pnt.player_id = :pid
        ORDER BY pnt.caps DESC NULLS LAST
    """, {"pid": player_id})

    p_row = player[0]
    if not any([p_row.get("attr_attacking"), p_row.get("attr_technical"),
                p_row.get("attr_tactical"), p_row.get("attr_defending"),
                p_row.get("attr_creativity")]):
        api_player = _api_get(f"/players/{player_id}/")
        if api_player and isinstance(api_player, dict):
            attrs = api_player.get("attributes") or {}
            if attrs:
                p_row = dict(p_row)
                p_row["attr_attacking"]  = attrs.get("attacking")
                p_row["attr_technical"]  = attrs.get("technical")
                p_row["attr_tactical"]   = attrs.get("tactical")
                p_row["attr_defending"]  = attrs.get("defending")
                p_row["attr_creativity"] = attrs.get("creativity")

    return {
        "player":       p_row,
        "career":       career[0] if career else {},
        "recent":       recent,
        "career_stats": career_stats,
        "transfers":    transfers,
        "national_team": national_team,
    }
