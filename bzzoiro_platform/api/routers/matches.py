"""
Matches router – endpoints for live scores, upcoming, match detail.
"""

from fastapi import APIRouter, HTTPException
from ..database import query
import requests, time
from datetime import datetime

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
    if r.status_code == 200:
        return r.json()
    return None


@router.get("/live")
def get_live_matches():
    """
    Get all currently live matches, enriched with DB data where available.
    Falls back to live API for real-time accuracy.
    """
    data = _api_get("/events/live/")
    if not data:
        return {"matches": []}

    results = data.get("events", []) if isinstance(data, dict) else data
    results = [m for m in results if m.get("status") not in ("finished", "cancelled", "postponed")]
    
    if not results:
        return {"matches": [], "count": 0}

    match_ids = [str(m["id"]) for m in results]
    ids_str = ",".join(match_ids)
    
    db_data = query(f"""
        SELECT p.match_id, p.prob_home, p.prob_draw, p.prob_away, 
               p.predicted_result AS predicted_winner, p.prob_btts, p.prob_over_25
        FROM predictions_ai p
        WHERE p.match_id IN ({ids_str})
    """)
    db_map = {row["match_id"]: row for row in db_data}
    
    for m in results:
        mid = m["id"]
        if "league_name" in m:
            m["league"] = m["league_name"]
            
        if mid in db_map:
            db_row = db_map[mid]
            m["prob_home"] = db_row["prob_home"]
            m["prob_draw"] = db_row["prob_draw"]
            m["prob_away"] = db_row["prob_away"]
            m["predicted_winner"] = db_row["predicted_winner"]

    return {"matches": results, "count": len(results)}


@router.get("/upcoming")
def get_upcoming_matches(league_id: int = None, limit: int = 50, offset: int = 0):
    """Get upcoming (not started) matches directly from DB to include AI edges."""
    where = ["m.status = 'notstarted'", "m.event_date > NOW()"]
    params: dict = {"limit": limit, "offset": offset}

    if league_id:
        where.append("(s.league_id = :league_id OR l.id = :league_id)")
        params["league_id"] = league_id

    where_sql = " AND ".join(where)

    rows = query(f"""
        SELECT
            m.id, m.event_date, m.status,
            m.home_score, m.away_score,
            m.home_xg_total, m.away_xg_total,
            m.round_number, m.round_name, m.group_name, m.home_score_ht, m.away_score_ht,
            ht.id   AS home_team_id,   ht.name AS home_team,
            at.id   AS away_team_id,   at.name AS away_team,
            l.id    AS league_id,      l.name  AS league,
            l.country,
            s.id    AS season_id,      s.name  AS season,
            p.prob_home, p.prob_draw, p.prob_away, p.predicted_result AS predicted_winner
        FROM matches m
        JOIN teams   ht ON ht.id = m.home_team_id
        JOIN teams   at ON at.id = m.away_team_id
        LEFT JOIN seasons s ON s.id = m.season_id
        LEFT JOIN leagues l ON l.id = COALESCE(s.league_id, m.league_id)
        LEFT JOIN predictions_ai p ON p.match_id = m.id
        WHERE {where_sql}
        ORDER BY m.event_date ASC
        LIMIT :limit OFFSET :offset
    """, params)
    
    return {"matches": rows, "count": len(rows)}


@router.get("/finished")
def get_finished_matches(
    league_id: int = None,
    season_id: int = None,
    team_id: int = None,
    limit: int = 50,
    offset: int = 0
):
    """Get finished matches from the local database."""
    where = ["m.status = 'finished'"]
    params: dict = {"limit": limit, "offset": offset}

    if league_id:
        where.append("(s.league_id = :league_id OR m.league_id = :league_id)")
        params["league_id"] = league_id
    if season_id:
        where.append("m.season_id = :season_id")
        params["season_id"] = season_id
    if team_id:
        where.append("(m.home_team_id = :team_id OR m.away_team_id = :team_id)")
        params["team_id"] = team_id

    where_sql = " AND ".join(where)

    rows = query(f"""
        SELECT
            m.id, m.event_date, m.status,
            m.home_score, m.away_score,
            m.home_xg_total, m.away_xg_total,
            m.round_number, m.round_name, m.group_name, m.home_score_ht, m.away_score_ht,
            ht.id   AS home_team_id,   ht.name AS home_team,
            at.id   AS away_team_id,   at.name AS away_team,
            l.id    AS league_id,      l.name  AS league,
            l.country,
            s.id    AS season_id,      s.name  AS season,
            p.prob_home, p.prob_draw, p.prob_away, p.predicted_result AS predicted_winner
        FROM matches m
        JOIN teams   ht ON ht.id = m.home_team_id
        JOIN teams   at ON at.id = m.away_team_id
        LEFT JOIN seasons s ON s.id = m.season_id
        LEFT JOIN leagues l ON l.id = COALESCE(s.league_id, m.league_id)
        LEFT JOIN predictions_ai p ON p.match_id = m.id
        WHERE {where_sql}
        ORDER BY m.event_date DESC
        LIMIT :limit OFFSET :offset
    """, params)
    return {"matches": rows, "count": len(rows)}


@router.get("/by_date")
def get_matches_by_date(date: str, tz_offset: int = 0):
    """
    Get all matches (finished, upcoming, live) for a specific local date.
    tz_offset is the user's UTC offset in minutes (e.g. +180 for UTC+3).
    We search DB using a +-1 day UTC window to handle timezone boundaries.
    For today/tomorrow we also query the external API to surface upcoming games
    not yet harvested into the local database.
    """
    from datetime import timedelta
    try:
        local_date = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return {"matches": [], "count": 0}

    offset = timedelta(minutes=tz_offset)
    utc_start = local_date - offset             # local 00:00 in UTC
    utc_end   = local_date - offset + timedelta(days=1)  # local 23:59 in UTC

    params = {"utc_start": utc_start.strftime("%Y-%m-%d %H:%M:%S"),
              "utc_end":   utc_end.strftime("%Y-%m-%d %H:%M:%S")}

    db_rows = query("""
        SELECT
            m.id, m.event_date, m.status, m.period,
            m.home_score, m.away_score,
            m.home_score_et, m.away_score_et,
            m.home_score_pen, m.away_score_pen,
            m.home_xg_total, m.away_xg_total,
            m.round_number, m.round_name, m.group_name, m.home_score_ht, m.away_score_ht,
            ht.id   AS home_team_id,   ht.name AS home_team,
            at.id   AS away_team_id,   at.name AS away_team,
            l.id    AS league_id,      l.name  AS league,
            l.country,
            s.id    AS season_id,      s.name  AS season,
            p.prob_home, p.prob_draw, p.prob_away, p.predicted_result AS predicted_winner
        FROM matches m
        JOIN teams   ht ON ht.id = m.home_team_id
        JOIN teams   at ON at.id = m.away_team_id
        LEFT JOIN seasons s ON s.id = m.season_id
        LEFT JOIN leagues l ON l.id = COALESCE(s.league_id, m.league_id)
        LEFT JOIN predictions_ai p ON p.match_id = m.id
        WHERE m.event_date >= :utc_start AND m.event_date < :utc_end
        ORDER BY m.event_date ASC
    """, params)

    db_map = {row["id"]: row for row in db_rows}

    from datetime import timezone, timedelta as td
    user_now_local = datetime.utcnow() + td(minutes=tz_offset)
    today_local    = user_now_local.strftime("%Y-%m-%d")
    tomorrow_local = (user_now_local + td(days=1)).strftime("%Y-%m-%d")
    is_today_or_tomorrow = date in (today_local, tomorrow_local)

    def is_in_window(date_val):
        if not date_val:
            return True
        try:
            if isinstance(date_val, str):
                dt = datetime.strptime(date_val[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")
            else:
                dt = date_val
            return utc_start <= dt < utc_end
        except:
            return True

    if is_today_or_tomorrow:
        api_data = _api_get("/events/", {"date_from": date, "date_to": date, "limit": 200})
        if api_data:
            api_events = api_data if isinstance(api_data, list) else \
                api_data.get("events", api_data.get("results", []))
            for e in api_events:
                mid = e.get("id")
                if not mid or not is_in_window(e.get("event_date")):
                    continue
                if "league_name" in e:
                    e["league"] = e["league_name"]
                if mid not in db_map:
                    db_map[mid] = e
                else:
                    if e.get("status") in ("inprogress", "1st_half", "2nd_half", "halftime"):
                        row = db_map[mid]
                        e["prob_home"] = row.get("prob_home")
                        e["prob_draw"] = row.get("prob_draw")
                        e["prob_away"] = row.get("prob_away")
                        e["predicted_winner"] = row.get("predicted_winner")
                        db_map[mid] = e

    if is_today_or_tomorrow:
        live_data = get_live_matches()
        live_matches = live_data.get("matches", [])
        for lm in live_matches:
            mid = lm["id"]
            if not is_in_window(lm.get("event_date")):
                continue
            if mid in db_map:
                row = db_map[mid]
                lm["prob_home"] = row.get("prob_home")
                lm["prob_draw"] = row.get("prob_draw")
                lm["prob_away"] = row.get("prob_away")
                lm["predicted_winner"] = row.get("predicted_winner")
            db_map[mid] = lm

    def norm_date(val):
        if not val:
            return "9999-12-31"
        if isinstance(val, str):
            return val.replace("T", " ")[:19]
        return str(val)[:19]

    result = sorted(db_map.values(), key=lambda x: norm_date(x.get("event_date")))
    return {"matches": result, "count": len(result)}


@router.get("/{match_id}")
def get_match_detail(match_id: int):
    """
    Full match detail: basic info, timeline, stats, player performance.
    Pulls from DB for static data, API for live accuracy.
    """
    rows = query("""
        SELECT
            m.*,
            ht.name AS home_team,   ht.id AS home_team_id,
            at.name AS away_team,   at.id AS away_team_id,
            v.name  AS venue_name,
            r.name  AS referee_name,
            l.name  AS league,      l.country,
            s.name  AS season,
            eo.mod_id,
            eo.odds AS all_odds,
            p.prob_home, p.prob_draw, p.prob_away,
            p.predicted_result AS predicted_winner,
            p.prob_over_25, p.prob_btts,
            p.pred_xg_home, p.pred_xg_away,
            p.score_probabilities
        FROM matches m
        JOIN teams   ht ON ht.id = m.home_team_id
        JOIN teams   at ON at.id = m.away_team_id
        LEFT JOIN venues  v ON v.id = m.venue_id
        LEFT JOIN referees r ON r.id = m.referee_id
        LEFT JOIN seasons  s ON s.id = m.season_id
        LEFT JOIN leagues  l ON l.id = s.league_id
        LEFT JOIN events_odds eo ON eo.bsd_id = m.id
        LEFT JOIN predictions_ai p ON p.match_id = m.id
        WHERE m.id = :mid
    """, {"mid": match_id})

    if not rows or rows[0].get("status") not in ("finished", "cancelled", "postponed"):
        try:
            import sys, os
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            if project_root not in sys.path:
                sys.path.insert(0, project_root)
            from bzzoiro_platform.harvester.harvest_multithreading import Harvester
            Harvester().process_match(match_id)
            
            rows = query("""
                SELECT
                    m.*,
                    ht.name AS home_team,   ht.id AS home_team_id,
                    at.name AS away_team,   at.id AS away_team_id,
                    v.name  AS venue_name,
                    r.name  AS referee_name,
                    l.name  AS league,      l.country,
                    s.name  AS season,
                    eo.mod_id,
                    eo.odds AS all_odds,
                    p.prob_home, p.prob_draw, p.prob_away,
                    p.predicted_result AS predicted_winner,
                    p.prob_over_25, p.prob_btts,
                    p.pred_xg_home, p.pred_xg_away,
                    p.score_probabilities
                FROM matches m
                JOIN teams   ht ON ht.id = m.home_team_id
                JOIN teams   at ON at.id = m.away_team_id
                LEFT JOIN venues  v ON v.id = m.venue_id
                LEFT JOIN referees r ON r.id = m.referee_id
                LEFT JOIN seasons  s ON s.id = m.season_id
                LEFT JOIN leagues  l ON l.id = s.league_id
                LEFT JOIN events_odds eo ON eo.bsd_id = m.id
                LEFT JOIN predictions_ai p ON p.match_id = m.id
                WHERE m.id = :mid
            """, {"mid": match_id})
        except Exception as e:
            print(f"Failed to harvest live match {match_id}: {e}")

        if rows and rows[0].get("status") in ("inprogress", "1st_half", "halftime", "2nd_half", "aet", "penalties"):
            try:
                import requests
                r = requests.get(f"https://sports.bzzoiro.com/api/v2/odds/?event_id={match_id}", headers=HEADERS, timeout=5)
                if r.status_code == 200:
                    live_odds_data = r.json()
                    results = live_odds_data.get("results", [])
                    if results:
                        import json
                        existing_odds = []
                        if rows[0].get("all_odds"):
                            if isinstance(rows[0]["all_odds"], list):
                                existing_odds = rows[0]["all_odds"]
                            elif isinstance(rows[0]["all_odds"], str):
                                try:
                                    existing_odds = json.loads(rows[0]["all_odds"])
                                except:
                                    pass
                        
                        odds_map = {}
                        for i, e_odd in enumerate(existing_odds):
                            key = f"{e_odd.get('bookmaker')}_{e_odd.get('market')}_{e_odd.get('selection')}_{e_odd.get('line')}"
                            odds_map[key] = i
                            
                        for o in results:
                            new_odd = {
                                "bookmaker": o.get("bookmaker_slug", ""),
                                "bookmaker_name": o.get("bookmaker_name", ""),
                                "market": o.get("market", "").upper(),
                                "kind": o.get("market", "").upper(),
                                "selection": o.get("outcome", ""),
                                "price": o.get("decimal_odds"),
                                "line": o.get("line")
                            }
                            key = f"{new_odd['bookmaker']}_{new_odd['market']}_{new_odd['selection']}_{new_odd['line']}"
                            if key in odds_map:
                                existing_odds[odds_map[key]] = new_odd
                            else:
                                existing_odds.append(new_odd)
                        
                        odds_json = json.dumps(existing_odds)
                        
                        from bzzoiro_platform.api.database import engine
                        from sqlalchemy import text
                        with engine.connect() as conn:
                            conn.execute(text("""
                                UPDATE events_odds 
                                SET odds = :odds, fetched_at = NOW(), status = 'inprogress'
                                WHERE bsd_id = :mid
                            """), {"odds": odds_json, "mid": match_id})
                            conn.commit()
                            
                        rows[0] = dict(rows[0])
                        rows[0]["all_odds"] = odds_json
            except Exception as e:
                print(f"Failed to fetch live odds for {match_id}: {e}")

    if not rows:
        raise HTTPException(status_code=404, detail="Match not found")
        
    match_data = rows[0]
    
    import json
    if match_data.get("all_odds") and isinstance(match_data["all_odds"], str):
        try:
            match_data["all_odds"] = json.loads(match_data["all_odds"])
        except Exception:
            pass

    if match_data.get("score_probabilities") and isinstance(match_data["score_probabilities"], str):
        try:
            match_data["score_probabilities"] = json.loads(match_data["score_probabilities"])
        except Exception:
            pass

    events = query("""
        SELECT me.*, t.name AS team_name,
               p_in.name AS player_name,
               p_out.name AS player_out_name
        FROM match_events me
        LEFT JOIN teams t ON t.id = me.team_id
        LEFT JOIN players p_in ON p_in.id = me.player_id
        LEFT JOIN players p_out ON p_out.id = me.player_out_id
        WHERE me.match_id = :mid
        ORDER BY me.minute ASC, me.added_time ASC
    """, {"mid": match_id})

    import json
    for ev in events:
        if ev["type"] == "GOAL" and ev.get("extra_data"):
            ed = ev["extra_data"]
            if isinstance(ed, str):
                try:
                    ed = json.loads(ed)
                except Exception:
                    ed = {}
            if isinstance(ed, dict):
                seq = ed.get("sequence", [])
                for s in seq:
                    if s.get("assist") is True:
                        ev["assist_name"] = s.get("player")
                        break

    team_stats = query("""
        SELECT tms.*, t.name AS team_name
        FROM team_match_stats tms
        JOIN teams t ON t.id = tms.team_id
        WHERE tms.match_id = :mid
        ORDER BY tms.period, t.name
    """, {"mid": match_id})

    players = query("""
        SELECT 
            pp.*, 
            COALESCE(pp.player_name, pl.name, 'Player ' || pp.player_id) AS player_name,
            t.name AS team_name
        FROM player_performance pp
        LEFT JOIN players pl ON pl.id = pp.player_id
        LEFT JOIN teams t ON t.id = pp.team_id
        WHERE pp.match_id = :mid
        ORDER BY pp.rating DESC NULLS LAST
    """, {"mid": match_id})

    lineups = query("""
        SELECT ml.*, t.name AS team_name
        FROM match_lineups ml
        LEFT JOIN teams t ON t.id = ml.team_id
        WHERE ml.match_id = :mid
        ORDER BY ml.is_starter DESC, ml.jersey_number ASC
    """, {"mid": match_id})

    unavailable = query("""
        SELECT up.*, t.name AS team_name
        FROM unavailable_players up
        LEFT JOIN teams t ON t.id = up.team_id
        WHERE up.match_id = :mid
        ORDER BY up.is_home DESC, up.status
    """, {"mid": match_id})

    return {
        "match":       match_data,
        "events":      events,
        "team_stats":  team_stats,
        "players":     players,
        "lineups":     lineups,
        "unavailable": unavailable,
    }


@router.get("/{match_id}/shots")
def get_match_shots(match_id: int):
    """Get all shot data for a match for the shotmap canvas."""
    rows = query("""
        SELECT
            s.*,
            COALESCE(pp.player_name, pl.name, 'Player ' || s.player_id) AS player_name,
            t.name AS team_name
        FROM shots s
        LEFT JOIN player_performance pp ON pp.player_id = s.player_id AND pp.match_id = s.match_id
        LEFT JOIN players pl ON pl.id = s.player_id
        LEFT JOIN teams t ON t.id = s.team_id
        WHERE s.match_id = :mid
        ORDER BY s.minute ASC
    """, {"mid": match_id})
    return {"shots": rows, "count": len(rows)}


@router.get("/{match_id}/momentum")
def get_match_momentum(match_id: int):
    """Minute-by-minute momentum for a match."""
    rows = query("""
        SELECT data
        FROM match_momentum
        WHERE match_id = :mid
    """, {"mid": match_id})
    
    if not rows:
        return {"momentum": []}
        
    return {"momentum": rows[0]["data"]}


@router.get("/{team1_id}/h2h/{team2_id}")
def get_head_to_head(team1_id: int, team2_id: int, limit: int = 10):
    """Last N head-to-head matches between two teams."""
    rows = query("""
        SELECT
            m.id, m.event_date, m.home_score, m.away_score,
            ht.name AS home_team, at.name AS away_team,
            l.name AS league, s.name AS season
        FROM matches m
        JOIN teams ht ON ht.id = m.home_team_id
        JOIN teams at ON at.id = m.away_team_id
        LEFT JOIN seasons s ON s.id = m.season_id
        LEFT JOIN leagues l ON l.id = COALESCE(s.league_id, m.league_id)
        WHERE (
            (m.home_team_id = :t1 AND m.away_team_id = :t2)
            OR
            (m.home_team_id = :t2 AND m.away_team_id = :t1)
        )
        AND m.status = 'finished'
        ORDER BY m.event_date DESC
        LIMIT :limit
    """, {"t1": team1_id, "t2": team2_id, "limit": limit})
    return {"matches": rows, "count": len(rows)}



@router.get("/{match_id}/odds/closing")
def get_match_odds_closing(match_id: int):
    """Closing odds for a match from all bookmakers."""
    rows = query("""
        SELECT *
        FROM match_odds_closing
        WHERE match_id = :mid
        ORDER BY market, outcome, bookmaker
    """, {"mid": match_id})
    return {"odds": rows, "count": len(rows)}

@router.get("/{match_id}/odds/timeline")
def get_match_odds_timeline(match_id: int):
    """Pre-match odds timeline."""
    rows = query("""
        SELECT *
        FROM match_odds_prematch
        WHERE match_id = :mid
        ORDER BY market, outcome, recorded_at ASC
    """, {"mid": match_id})
    return {"odds": rows, "count": len(rows)}

@router.get("/{match_id}/odds/live")
def get_match_odds_live(match_id: int):
    """In-game live odds timeline."""
    rows = query("""
        SELECT *
        FROM match_odds_in_game
        WHERE match_id = :mid
        ORDER BY match_minute ASC, recorded_at ASC
    """, {"mid": match_id})
    return {"odds": rows, "count": len(rows)}
