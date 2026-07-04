"""
Venues router – stadium/ground search and profile.
"""

from fastapi import APIRouter, HTTPException
from ..database import query

router = APIRouter()


@router.get("/")
def list_venues(search: str = None, limit: int = 50):
    """List venues, optionally filter by name."""
    where, params = [], {"limit": limit}
    if search:
        where.append("LOWER(name) LIKE LOWER(:q)")
        params["q"] = f"%{search}%"
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    rows = query(f"""
        SELECT id, name, city, country, capacity, built_year
        FROM venues
        {where_sql}
        ORDER BY name
        LIMIT :limit
    """, params)
    return {"venues": rows, "count": len(rows)}


@router.get("/{venue_id}")
def get_venue(venue_id: int):
    """Venue profile with basic details."""
    rows = query("SELECT * FROM venues WHERE id = :id", {"id": venue_id})
    if not rows:
        raise HTTPException(status_code=404, detail="Venue not found")

    home_teams = query("""
        SELECT id, name, country FROM teams WHERE venue_id = :vid
        ORDER BY name
    """, {"vid": venue_id})

    recent = query("""
        SELECT m.id, m.event_date, m.home_score, m.away_score, m.status,
               ht.name AS home_team, ht.id AS home_team_id,
               at.name AS away_team, at.id AS away_team_id
        FROM matches m
        JOIN teams ht ON ht.id = m.home_team_id
        JOIN teams at ON at.id = m.away_team_id
        WHERE m.venue_id = :vid AND m.status = 'finished'
        ORDER BY m.event_date DESC
        LIMIT 10
    """, {"vid": venue_id})

    return {
        "venue": rows[0],
        "home_teams": home_teams,
        "recent_matches": recent,
    }
