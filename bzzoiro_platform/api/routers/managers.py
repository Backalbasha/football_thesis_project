"""
Managers router – manager/coach profile, career history, recent results.
"""

from fastapi import APIRouter, HTTPException
from ..database import query

router = APIRouter()


@router.get("/")
def list_managers(search: str = None, limit: int = 50):
    """List managers, optionally filter by name."""
    where, params = [], {"limit": limit}
    if search:
        where.append("LOWER(c.name) LIKE LOWER(:q)")
        params["q"] = f"%{search}%"
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    rows = query(f"""
        SELECT c.*, t.name AS current_team_name
        FROM coaches c
        LEFT JOIN teams t ON t.id = c.current_team_id
        {where_sql}
        ORDER BY c.name
        LIMIT :limit
    """, params)
    return {"managers": rows, "count": len(rows)}


@router.get("/{manager_id}")
def get_manager(manager_id: int):
    """
    Full manager profile:
      - coach info (from coaches table)
      - career stints (manager_career)
      - recent match results (manager_matches)
    """
    coach = query("""
        SELECT c.*, t.name AS current_team_name
        FROM coaches c
        LEFT JOIN teams t ON t.id = c.current_team_id
        WHERE c.id = :mid
    """, {"mid": manager_id})

    if not coach:
        raise HTTPException(status_code=404, detail="Manager not found")

    career = query("""
        SELECT mc.*
        FROM manager_career mc
        WHERE mc.manager_id = :mid
        ORDER BY mc.start_date DESC NULLS LAST
    """, {"mid": manager_id})

    recent = query("""
        SELECT mm.*
        FROM manager_matches mm
        WHERE mm.manager_id = :mid
        ORDER BY mm.event_date DESC
        LIMIT 20
    """, {"mid": manager_id})

    record = query("""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN result = 'W' THEN 1 ELSE 0 END) AS wins,
            SUM(CASE WHEN result = 'D' THEN 1 ELSE 0 END) AS draws,
            SUM(CASE WHEN result = 'L' THEN 1 ELSE 0 END) AS losses
        FROM manager_matches
        WHERE manager_id = :mid
    """, {"mid": manager_id})

    return {
        "manager": coach[0],
        "career":  career,
        "recent":  recent,
        "record":  record[0] if record else {},
    }
