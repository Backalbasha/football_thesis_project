"""
Leagues router – list, standings, seasons.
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
    r = requests.get(url, headers=HEADERS, params=params, timeout=10)
    return r.json() if r.status_code == 200 else None


@router.get("/")
def list_leagues(search: str = None, limit: int = 100):
    """List all leagues in the local DB, optionally filtered by name."""
    if search:
        rows = query(
            "SELECT * FROM leagues WHERE LOWER(name) LIKE LOWER(:q) ORDER BY country, name LIMIT :limit",
            {"q": f"%{search}%", "limit": limit}
        )
        return {"leagues": rows, "count": len(rows)}

    rows = query("SELECT * FROM leagues ORDER BY country, name LIMIT :limit", {"limit": limit})
    if rows:
        return {"leagues": rows, "count": len(rows)}

    data = _api_get("/leagues/")
    results = data.get("results", []) if isinstance(data, dict) else (data or [])
    return {"leagues": results, "count": len(results)}


@router.get("/{league_id}/standings")
def get_standings(league_id: int, season_id: int = None):
    """
    Compute standings from match results in DB.
    Auto-detects group stage tournaments and returns per-group tables.
    Returns table with: P W D L GF GA GD Pts
    """
    if not season_id:
        seasons = query("""
            SELECT id FROM seasons
            WHERE league_id = :lid
            ORDER BY is_current DESC, id DESC
            LIMIT 1
        """, {"lid": league_id})
        if not seasons:
            raise HTTPException(status_code=404, detail="No seasons found for this league")
        season_id = seasons[0]["id"]

    group_check = query("""
        SELECT COUNT(*) AS cnt FROM matches
        WHERE season_id = :sid AND group_name IS NOT NULL AND group_name != ''
    """, {"sid": season_id})
    has_groups = group_check and group_check[0]["cnt"] > 0

    knockout_check = query("""
        SELECT COUNT(*) AS cnt FROM matches
        WHERE season_id = :sid AND group_name IS NULL
          AND round_name IS NOT NULL AND round_name != ''
    """, {"sid": season_id})
    has_knockout = knockout_check and knockout_check[0]["cnt"] > 0

    def compute_standings(extra_where="", extra_params=None):
        params = {"sid": season_id}
        if extra_params:
            params.update(extra_params)
        return query(f"""
            SELECT
                t.id AS team_id,
                t.name AS team,
                m.group_name,
                COUNT(*)                                         AS played,
                SUM(CASE
                    WHEN m.home_team_id = t.id AND m.home_score > m.away_score THEN 1
                    WHEN m.away_team_id = t.id AND m.away_score > m.home_score THEN 1
                    ELSE 0 END)                                  AS won,
                SUM(CASE
                    WHEN m.home_score = m.away_score THEN 1
                    ELSE 0 END)                                  AS drawn,
                SUM(CASE
                    WHEN m.home_team_id = t.id AND m.home_score < m.away_score THEN 1
                    WHEN m.away_team_id = t.id AND m.away_score < m.home_score THEN 1
                    ELSE 0 END)                                  AS lost,
                SUM(CASE
                    WHEN m.home_team_id = t.id THEN m.home_score
                    WHEN m.away_team_id = t.id THEN m.away_score
                    ELSE 0 END)                                  AS goals_for,
                SUM(CASE
                    WHEN m.home_team_id = t.id THEN m.away_score
                    WHEN m.away_team_id = t.id THEN m.home_score
                    ELSE 0 END)                                  AS goals_against,
                SUM(CASE
                    WHEN m.home_team_id = t.id AND m.home_score > m.away_score THEN 3
                    WHEN m.away_team_id = t.id AND m.away_score > m.home_score THEN 3
                    WHEN m.home_score = m.away_score THEN 1
                    ELSE 0 END)                                  AS points
            FROM matches m
            JOIN teams t ON (t.id = m.home_team_id OR t.id = m.away_team_id)
            WHERE m.season_id = :sid
              AND m.status = 'finished'
              AND m.home_score IS NOT NULL
              AND m.away_score IS NOT NULL
              {extra_where}
            GROUP BY t.id, t.name, m.group_name
            ORDER BY points DESC,
                (SUM(CASE
                    WHEN m.home_team_id = t.id THEN m.home_score - m.away_score
                    WHEN m.away_team_id = t.id THEN m.away_score - m.home_score
                    ELSE 0 END)) DESC, goals_for DESC
        """, params)

    league_info = query("SELECT * FROM leagues WHERE id = :lid", {"lid": league_id})
    season_info = query("SELECT * FROM seasons WHERE id = :sid", {"sid": season_id})

    if has_groups:
        group_rows = query("""
            SELECT DISTINCT group_name FROM matches
            WHERE season_id = :sid AND group_name IS NOT NULL AND group_name != ''
            ORDER BY group_name
        """, {"sid": season_id})
        group_names = [r["group_name"] for r in group_rows]

        groups = {}
        for gname in group_names:
            g_rows = query("""
                SELECT
                    t.id AS team_id,
                    t.name AS team,
                    COUNT(*)                                         AS played,
                    SUM(CASE
                        WHEN m.home_team_id = t.id AND m.home_score > m.away_score THEN 1
                        WHEN m.away_team_id = t.id AND m.away_score > m.home_score THEN 1
                        ELSE 0 END)                                  AS won,
                    SUM(CASE
                        WHEN m.home_score = m.away_score THEN 1
                        ELSE 0 END)                                  AS drawn,
                    SUM(CASE
                        WHEN m.home_team_id = t.id AND m.home_score < m.away_score THEN 1
                        WHEN m.away_team_id = t.id AND m.away_score < m.home_score THEN 1
                        ELSE 0 END)                                  AS lost,
                    SUM(CASE
                        WHEN m.home_team_id = t.id THEN m.home_score
                        WHEN m.away_team_id = t.id THEN m.away_score
                        ELSE 0 END)                                  AS goals_for,
                    SUM(CASE
                        WHEN m.home_team_id = t.id THEN m.away_score
                        WHEN m.away_team_id = t.id THEN m.home_score
                        ELSE 0 END)                                  AS goals_against,
                    SUM(CASE
                        WHEN m.home_team_id = t.id AND m.home_score > m.away_score THEN 3
                        WHEN m.away_team_id = t.id AND m.away_score > m.home_score THEN 3
                        WHEN m.home_score = m.away_score THEN 1
                        ELSE 0 END)                                  AS points
                FROM matches m
                JOIN teams t ON (t.id = m.home_team_id OR t.id = m.away_team_id)
                WHERE m.season_id = :sid
                  AND m.group_name = :gname
                  AND m.status = 'finished'
                  AND m.home_score IS NOT NULL
                  AND m.away_score IS NOT NULL
                GROUP BY t.id, t.name
                ORDER BY points DESC,
                    (SUM(CASE
                        WHEN m.home_team_id = t.id THEN m.home_score - m.away_score
                        WHEN m.away_team_id = t.id THEN m.away_score - m.home_score
                        ELSE 0 END)) DESC, goals_for DESC
            """, {"sid": season_id, "gname": gname})

            for i, row in enumerate(g_rows):
                row["goal_diff"] = (row["goals_for"] or 0) - (row["goals_against"] or 0)
                row["rank"] = i + 1
            groups[gname] = g_rows

        return {
            "tournament_type": "group_stage",
            "league":  league_info[0] if league_info else {},
            "season":  season_info[0] if season_info else {"id": season_id},
            "groups":  groups,
            "table":   [],
            "count":   0,
        }

    rows = query("""
        SELECT
            t.id AS team_id,
            t.name AS team,
            COUNT(*)                                         AS played,
            SUM(CASE
                WHEN m.home_team_id = t.id AND m.home_score > m.away_score THEN 1
                WHEN m.away_team_id = t.id AND m.away_score > m.home_score THEN 1
                ELSE 0 END)                                  AS won,
            SUM(CASE
                WHEN m.home_score = m.away_score THEN 1
                ELSE 0 END)                                  AS drawn,
            SUM(CASE
                WHEN m.home_team_id = t.id AND m.home_score < m.away_score THEN 1
                WHEN m.away_team_id = t.id AND m.away_score < m.home_score THEN 1
                ELSE 0 END)                                  AS lost,
            SUM(CASE
                WHEN m.home_team_id = t.id THEN m.home_score
                WHEN m.away_team_id = t.id THEN m.away_score
                ELSE 0 END)                                  AS goals_for,
            SUM(CASE
                WHEN m.home_team_id = t.id THEN m.away_score
                WHEN m.away_team_id = t.id THEN m.home_score
                ELSE 0 END)                                  AS goals_against,
            SUM(CASE
                WHEN m.home_team_id = t.id AND m.home_score > m.away_score THEN 3
                WHEN m.away_team_id = t.id AND m.away_score > m.home_score THEN 3
                WHEN m.home_score = m.away_score THEN 1
                ELSE 0 END)                                  AS points
        FROM matches m
        JOIN teams t ON (t.id = m.home_team_id OR t.id = m.away_team_id)
        WHERE m.season_id = :sid
          AND m.status = 'finished'
          AND m.home_score IS NOT NULL
          AND m.away_score IS NOT NULL
          AND m.round_number IS NOT NULL
          AND (m.round_name IS NULL OR m.round_name = '' OR 
               (m.round_name NOT IN ('Round of 64', 'Round of 32', 'Round of 16', 'Quarterfinals', 'Semifinals', 'Final', 'Playoffs', 'Playoff round', 'Placement match', 'Match for 3rd place', 'Match for 5th place')
                AND m.round_name NOT ILIKE '%Qualification%'))
        GROUP BY t.id, t.name
        ORDER BY points DESC, (SUM(CASE
            WHEN m.home_team_id = t.id THEN m.home_score - m.away_score
            WHEN m.away_team_id = t.id THEN m.away_score - m.home_score
            ELSE 0 END)) DESC, goals_for DESC
    """, {"sid": season_id})

    for i, row in enumerate(rows):
        row["goal_diff"] = (row["goals_for"] or 0) - (row["goals_against"] or 0)
        row["rank"] = i + 1

    tournament_type = "knockout" if (has_knockout and not rows) else "domestic"

    return {
        "tournament_type": tournament_type,
        "league":  league_info[0] if league_info else {},
        "season":  season_info[0] if season_info else {"id": season_id},
        "table":   rows,
        "count":   len(rows),
    }


@router.get("/{league_id}/seasons")
def get_league_seasons(league_id: int):
    """Get all seasons for a league."""
    rows = query("""
        SELECT * FROM seasons WHERE league_id = :lid
        ORDER BY is_current DESC, year DESC, name DESC
    """, {"lid": league_id})

    if not rows:
        data = _api_get(f"/leagues/{league_id}/seasons/")
        seasons = data.get("seasons", []) if isinstance(data, dict) else (data or [])
        return {"seasons": seasons}

    return {"seasons": rows}


@router.get("/{league_id}/matches")
def get_league_matches(
    league_id: int,
    season_id: int = None,
    status: str = None,
    round_number: int = None,
    round_name: str = None,
    limit: int = 50
):
    """Get matches for a league, optionally filtered by season, status, and round."""
    where = ["s.league_id = :lid"]
    params = {"lid": league_id, "limit": limit}

    if season_id:
        where.append("m.season_id = :sid")
        params["sid"] = season_id
    if status:
        where.append("m.status = :status")
        params["status"] = status
    if round_number:
        where.append("m.round_number = :round_num")
        params["round_num"] = round_number
    if round_name is not None:
        where.append("COALESCE(m.round_name, '') = :round_name")
        params["round_name"] = round_name

    rows = query(f"""
        SELECT
            m.id, m.event_date, m.status, m.period,
            m.home_score, m.away_score,
            m.home_score_et, m.away_score_et,
            m.home_score_pen, m.away_score_pen,
            m.home_xg_total, m.away_xg_total,
            m.round_number, m.round_name, m.group_name,
            ht.name AS home_team, ht.id AS home_team_id,
            at.name AS away_team, at.id AS away_team_id,
            s.name AS season
        FROM matches m
        JOIN teams ht ON ht.id = m.home_team_id
        JOIN teams at ON at.id = m.away_team_id
        JOIN seasons s ON s.id = m.season_id
        WHERE {" AND ".join(where)}
        ORDER BY m.event_date DESC, m.id DESC
        LIMIT :limit
    """, params)

    if not rows:
        api_params = {"league_id": league_id, "limit": limit}
        if status:
            api_params["status"] = status
        
        data = _api_get("/events/", api_params)
        events = data.get("events", []) if isinstance(data, dict) else (data.get("results", []) if isinstance(data, dict) else [])
        if not events and isinstance(data, list):
            events = data
        if not events and isinstance(data, dict) and "results" in data:
            events = data["results"]
            
        mapped_rows = []
        for e in events:
            mapped_rows.append({
                "id": e.get("id"),
                "event_date": e.get("event_date"),
                "status": e.get("status"),
                "period": e.get("period"),
                "home_score": e.get("home_score"),
                "away_score": e.get("away_score"),
                "home_score_et": e.get("extra_time_score", {}).get("home") if isinstance(e.get("extra_time_score"), dict) else None,
                "away_score_et": e.get("extra_time_score", {}).get("away") if isinstance(e.get("extra_time_score"), dict) else None,
                "home_score_pen": e.get("penalty_shootout", {}).get("home") if isinstance(e.get("penalty_shootout"), dict) else None,
                "away_score_pen": e.get("penalty_shootout", {}).get("away") if isinstance(e.get("penalty_shootout"), dict) else None,
                "home_xg_total": None,
                "away_xg_total": None,
                "round_number": e.get("round_number"),
                "round_name": e.get("round_name"),
                "group_name": e.get("group_name"),
                "home_team": e.get("home_team"),
                "home_team_id": e.get("home_team_id"),
                "away_team": e.get("away_team"),
                "away_team_id": e.get("away_team_id"),
                "season": ""
            })
        return {"matches": mapped_rows, "count": len(mapped_rows)}

    return {"matches": rows, "count": len(rows)}


@router.get("/{league_id}/seasons/{season_id}/rounds")
def get_season_rounds(league_id: int, season_id: int):
    """Get a list of distinct rounds (number and name) containing matches in that season."""
    rows = query("""
        SELECT DISTINCT round_number, round_name
        FROM matches
        WHERE season_id = :sid AND round_number IS NOT NULL
        ORDER BY 
            CASE 
                WHEN round_name ILIKE '%Qualification%' THEN 1
                WHEN round_name IS NULL OR round_name = '' OR round_name ILIKE 'Matchday%' OR round_name ILIKE 'Round %' AND round_name NOT ILIKE 'Round of%' THEN 2
                WHEN round_name ILIKE '%Playoff%' THEN 3
                WHEN round_name ILIKE 'Round of 64%' THEN 4
                WHEN round_name ILIKE 'Round of 32%' THEN 5
                WHEN round_name ILIKE 'Round of 16%' THEN 6
                WHEN round_name ILIKE 'Quarter%' THEN 7
                WHEN round_name ILIKE 'Semi%' THEN 8
                WHEN round_name ILIKE 'Final%' THEN 9
                ELSE 10
            END,
            round_number, round_name
    """, {"sid": season_id})
    
    rounds = []
    for r in rows:
        r_num = r["round_number"]
        r_name = r["round_name"]
        display_name = r_name if r_name else f"Matchday {r_num}"
        key = f"{r_num}|{r_name or ''}"
        rounds.append({"key": key, "number": r_num, "name": r_name, "display": display_name})
        
    return {"rounds": rounds, "count": len(rounds)}


@router.get("/{league_id}/seasons/{season_id}/structure")
def get_season_structure(league_id: int, season_id: int):
    """
    Analyse which content sections exist for this season based on actual match data.
    Returns a set of available tabs so the frontend can show only relevant ones.
    """
    checks = query("""
        SELECT
            -- group stage: has group_name
            COUNT(CASE WHEN group_name IS NOT NULL AND group_name != '' THEN 1 END) AS group_stage_count,
            -- regular matchday rounds (domestic)
            COUNT(CASE WHEN round_number IS NOT NULL AND
                (round_name IS NULL OR round_name = '' OR
                 (round_name NOT ILIKE '%qualification%' AND
                  round_name NOT ILIKE '%playoff%' AND round_name NOT ILIKE '%semi%' AND
                  round_name NOT ILIKE '%final%' AND round_name NOT ILIKE 'round of%' AND
                  round_name NOT ILIKE '%quarter%'))
                AND (group_name IS NULL OR group_name = '')
            THEN 1 END) AS regular_count,
            -- any knockout/playoff/qualification round
            COUNT(CASE WHEN round_name ILIKE '%qualification%' OR 
                            round_name ILIKE '%playoff%' OR 
                            round_name ILIKE '%semi%' OR 
                            round_name ILIKE '%final%' OR 
                            round_name ILIKE 'round of%' OR 
                            round_name ILIKE '%quarter%'
            THEN 1 END) AS knockout_count
        FROM matches
        WHERE season_id = :sid
    """, {"sid": season_id})

    c = checks[0] if checks else {}
    has_groups    = (c.get("group_stage_count") or 0) > 0
    has_regular   = (c.get("regular_count") or 0) > 0
    has_knockouts = (c.get("knockout_count") or 0) > 0

    tabs = []
    if has_groups or has_regular:
        tabs.append("standings")
    if has_knockouts:
        tabs.append("knockouts")
    tabs.append("matches")

    return {
        "season_id": season_id,
        "league_id": league_id,
        "tabs": tabs,
        "has_groups": has_groups,
        "has_regular": has_regular,
        "has_knockouts": has_knockouts
    }
