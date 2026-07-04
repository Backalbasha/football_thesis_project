"""
Teams router – team profile, recent form, top scorers, squad, upcoming fixtures.
"""

from fastapi import APIRouter, HTTPException
from ..database import query

router = APIRouter()


@router.get("/")
def list_teams(search: str = None, limit: int = 50):
    """List teams, optionally search by name."""
    if search:
        rows = query(
            "SELECT * FROM teams WHERE LOWER(name) LIKE LOWER(:q) ORDER BY name LIMIT :limit",
            {"q": f"%{search}%", "limit": limit}
        )
    else:
        rows = query("SELECT * FROM teams ORDER BY name LIMIT :limit", {"limit": limit})
    return {"teams": rows, "count": len(rows)}


@router.get("/{team_id}")
def get_team(team_id: int, season_id: int = None):
    """Full team profile with recent form, squad, fixtures, and top scorers."""
    team = query("SELECT * FROM teams WHERE id = :id", {"id": team_id})
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    recent = query("""
        SELECT
            m.id, m.event_date, m.home_score, m.away_score, m.status,
            ht.name AS home_team, ht.id AS home_team_id,
            at.name AS away_team, at.id AS away_team_id,
            l.name AS league
        FROM matches m
        JOIN teams ht ON ht.id = m.home_team_id
        JOIN teams at ON at.id = m.away_team_id
        LEFT JOIN seasons s ON s.id = m.season_id
        LEFT JOIN leagues l ON l.id = COALESCE(s.league_id, m.league_id)
        WHERE (m.home_team_id = :tid OR m.away_team_id = :tid)
          AND m.status IN ('finished', 'aet', 'penalties')
        ORDER BY m.event_date DESC
        LIMIT 10
    """, {"tid": team_id})

    form = []
    for m in recent[:5]:
        ht = m["home_team_id"]
        hs = m["home_score"]
        as_ = m["away_score"]
        if hs is None or as_ is None:
            continue
        if ht == team_id:
            form.append("W" if hs > as_ else ("D" if hs == as_ else "L"))
        else:
            form.append("W" if as_ > hs else ("D" if as_ == hs else "L"))

    stats_query = """
        SELECT
            COUNT(*) AS played,
            SUM(CASE
                WHEN home_team_id = :tid AND home_score > away_score THEN 1
                WHEN away_team_id = :tid AND away_score > home_score THEN 1
                ELSE 0 END) AS won,
            SUM(CASE WHEN home_score = away_score THEN 1 ELSE 0 END) AS drawn,
            SUM(CASE
                WHEN home_team_id = :tid AND home_score < away_score THEN 1
                WHEN away_team_id = :tid AND away_score < home_score THEN 1
                ELSE 0 END) AS lost,
            SUM(CASE
                WHEN home_team_id = :tid THEN home_score
                WHEN away_team_id = :tid THEN away_score
                ELSE 0 END) AS goals_for,
            SUM(CASE
                WHEN home_team_id = :tid THEN away_score
                WHEN away_team_id = :tid THEN home_score
                ELSE 0 END) AS goals_against
        FROM matches
        WHERE (home_team_id = :tid OR away_team_id = :tid)
          AND status IN ('finished', 'aet', 'penalties')
    """
    stats_params = {"tid": team_id}
    if season_id:
        stats_query += " AND season_id = :sid"
        stats_params["sid"] = season_id
        
    stats = query(stats_query, stats_params)

    available_seasons = query("""
        SELECT DISTINCT s.id AS season_id, s.year, l.name AS league_name
        FROM matches m
        JOIN seasons s ON s.id = m.season_id
        JOIN leagues l ON l.id = s.league_id
        WHERE (m.home_team_id = :tid OR m.away_team_id = :tid)
        ORDER BY s.year DESC, l.name
    """, {"tid": team_id})

    scorers = query("""
        SELECT
            pp.player_id,
            COALESCE(pp.player_name, pl.name, 'Player ' || pp.player_id) AS player_name,
            SUM(pp.goals) AS total_goals,
            SUM(pp.assists) AS total_assists,
            ROUND(AVG(pp.rating)::numeric, 2) AS avg_rating,
            COUNT(*) AS matches_played
        FROM player_performance pp
        LEFT JOIN players pl ON pl.id = pp.player_id
        WHERE pp.team_id = :tid AND pp.goals > 0
        GROUP BY pp.player_id, pp.player_name, pl.name
        ORDER BY total_goals DESC
        LIMIT 10
    """, {"tid": team_id})

    coach = query("""
        SELECT c.id, c.name, c.country, c.tactical_profile, c.preferred_formation, c.win_pct
        FROM matches m
        JOIN coaches c ON (
            (m.home_team_id = :tid AND c.id = m.home_coach_id) OR
            (m.away_team_id = :tid AND c.id = m.away_coach_id)
        )
        WHERE m.home_team_id = :tid OR m.away_team_id = :tid
        ORDER BY m.event_date DESC
        LIMIT 1
    """, {"tid": team_id})

    squad = query("""
        SELECT
            p.id, p.name, p.short_name, p.position, p.specific_position,
            p.nationality, p.date_of_birth, p.height_cm, p.current_jersey_number,
            p.market_value_eur, p.preferred_foot
        FROM players p
        WHERE p.team_id = :tid
        ORDER BY
            CASE p.position WHEN 'G' THEN 1 WHEN 'D' THEN 2 WHEN 'M' THEN 3 WHEN 'F' THEN 4 ELSE 5 END,
            p.current_jersey_number ASC NULLS LAST,
            p.name
    """, {"tid": team_id})

    fixtures = query("""
        SELECT *
        FROM team_fixtures
        WHERE team_id = :tid
          AND event_date >= NOW()
        ORDER BY event_date ASC
        LIMIT 10
    """, {"tid": team_id})

    return {
        "team":     team[0],
        "form":     form,
        "stats":    stats[0] if stats else {},
        "recent":   recent,
        "scorers":  scorers,
        "coach":    coach[0] if coach else None,
        "squad":    squad,
        "fixtures": fixtures,
        "available_seasons": available_seasons,
    }
