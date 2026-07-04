"""
Main harvester: Fetches data from sports.bzzoiro API
and writes directly into PostgreSQL (v2 — expanded schema).

Run: py harvester/harvest.py
  or: py harvester/harvest.py --league 1 --season 1  (targeted run)
  or: py harvester/harvest.py --live                  (refresh live matches)
  or: py harvester/harvest.py --max 10               (limit matches for testing)
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime

import requests
import psycopg2
from psycopg2.extras import execute_values

BASE_URL   = "https://sports.bzzoiro.com/api/v2"
import os
from dotenv import load_dotenv

load_dotenv()

API_TOKEN  = os.getenv("BZZOIRO_API_KEY", "")
HEADERS    = {"Authorization": f"Token {API_TOKEN}", "Content-Type": "application/json"}

DB_USER = "postgres"
import os
from dotenv import load_dotenv
load_dotenv()
DB_PASS = os.getenv("DB_PASS", "football_db")
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "football_bzzoiro"

DELAY = 0.3   # seconds between API calls
import argparse

_temp_parser = argparse.ArgumentParser(add_help=False)
_temp_parser.add_argument("--league", type=int)
_args, _ = _temp_parser.parse_known_args()

_suffix = f"_{_args.league}" if _args.league else ""

CHECKPOINT_FILE = Path(__file__).parent / f"harvest_checkpoint{_suffix}.json"
LOG_FILE        = Path(__file__).parent / f"harvest{_suffix}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
log = logging.getLogger("harvester")


class APIClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def get(self, endpoint, params=None, retries=2):
        url = f"{BASE_URL}{endpoint}"
        if not url.endswith("/") and "?" not in url:
            url += "/"
            
        for attempt in range(retries + 1):
            time.sleep(DELAY)
            try:
                r = self.session.get(url, params=params, timeout=15)
                r.raise_for_status()
                return r.json()
            except requests.RequestException as e:
                if attempt < retries:
                    log.info(f"API timeout/error {url}, retrying ({attempt+1}/{retries})...")
                    time.sleep(1)  # brief pause before retry
                    continue
                log.warning(f"API error {url} after {retries} retries: {e}")
                return None

    def get_leagues(self):
        data = self.get("/leagues/")
        if isinstance(data, dict):
            return data.get("results", [])
        return data or []

    def get_seasons(self, league_id):
        data = self.get(f"/leagues/{league_id}/seasons/")
        if isinstance(data, dict):
            return data.get("seasons", [])
        return data or []

    def get_matches(self, league_id, season_id, status="finished"):
        all_matches = []
        params = {"league_id": league_id, "season_id": season_id, "status": status, "limit": 100}
        data = self.get("/events/", params=params)
        if not data:
            return []
        if isinstance(data, dict):
            all_matches.extend(data.get("results", []))
            while data.get("next"):
                time.sleep(DELAY)
                try:
                    r = self.session.get(data["next"], timeout=15)
                    data = r.json()
                    all_matches.extend(data.get("results", []))
                except Exception:
                    break
        else:
            all_matches = data
        return all_matches

    def get_live_matches(self):
        data = self.get("/events/", params={"status": "inprogress", "limit": 100})
        if isinstance(data, dict):
            return data.get("results", [])
        return data or []

    def get_match_detail(self, event_id):
        return {
            "basic":        self.get(f"/events/{event_id}/"),
            "incidents":    self.get(f"/events/{event_id}/incidents/"),
            "stats":        self.get(f"/events/{event_id}/stats/"),
            "player_stats": self.get(f"/events/{event_id}/player-stats/"),
            "lineups":      self.get(f"/events/{event_id}/lineups/"),
            "predictions":  self.get("/predictions/", params={"event_id": event_id}),
        }


class Checkpoint:
    def __init__(self):
        self.data = self._load()

    def _load(self):
        if CHECKPOINT_FILE.exists():
            with open(CHECKPOINT_FILE) as f:
                return json.load(f)
        return {"done_leagues": [], "done_matches": []}

    def save(self):
        with open(CHECKPOINT_FILE, "w") as f:
            json.dump(self.data, f, indent=2)

    def is_match_done(self, mid):
        return mid in self.data["done_matches"]

    def mark_match(self, mid):
        if mid not in self.data["done_matches"]:
            self.data["done_matches"].append(mid)
            self.save()

    def mark_league(self, lid):
        if lid not in self.data["done_leagues"]:
            self.data["done_leagues"].append(lid)
            self.save()

    def is_league_done(self, lid):
        return lid in self.data["done_leagues"]


class DBWriter:
    def __init__(self):
        self.conn = psycopg2.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASS,
            dbname=DB_NAME
        )
        self.conn.autocommit = False

    def close(self):
        self.conn.close()

    def _val(self, obj, *keys, default=None):
        """Safely navigate nested dicts."""
        for k in keys:
            if not isinstance(obj, dict):
                return default
            obj = obj.get(k, default)
            if obj is None:
                return default
        return obj

    def _pct_val(self, obj, key):
        """Get value from a {value, total, pct} structure."""
        v = obj.get(key)
        if isinstance(v, dict):
            return v.get("value")
        return v

    def _pct_total(self, obj, key):
        v = obj.get(key)
        if isinstance(v, dict):
            return v.get("total")
        return None

    def upsert_league(self, league):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO leagues (id, name, country, is_active)
                VALUES (%s, %s, %s, TRUE)
                ON CONFLICT (id) DO UPDATE
                  SET name=EXCLUDED.name, country=EXCLUDED.country
            """, (league["id"], league.get("name"), league.get("country")))
        self.conn.commit()

    def upsert_season(self, season, league_id):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO seasons (id, league_id, name, year, is_current)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE
                  SET name=EXCLUDED.name, year=EXCLUDED.year, is_current=EXCLUDED.is_current
            """, (
                season["id"], league_id,
                season.get("name"), season.get("year"),
                season.get("is_current", False)
            ))
        self.conn.commit()

    def upsert_venue(self, venue_id, name=None):
        if not venue_id:
            return
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO venues (id, name)
                VALUES (%s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (venue_id, name or f"Venue {venue_id}"))
        self.conn.commit()

    def upsert_referee(self, referee_id, name=None):
        if not referee_id:
            return
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO referees (id, name)
                VALUES (%s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (referee_id, name or f"Referee {referee_id}"))
        self.conn.commit()

    def upsert_coach(self, coach_id, name=None):
        if not coach_id:
            return
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO coaches (id, name)
                VALUES (%s, %s)
                ON CONFLICT (id) DO NOTHING
            """, (coach_id, name or f"Coach {coach_id}"))
        self.conn.commit()

    def upsert_team(self, team_id, name, short_name=None, country=None):
        if not team_id:
            return
            
        if team_id == 1247:
            name = "Wolverhampton"
            short_name = "Wolves"
            
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO teams (id, name, short_name, country)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE
                  SET name=EXCLUDED.name, short_name=COALESCE(EXCLUDED.short_name, teams.short_name)
            """, (team_id, name, short_name, country))
        self.conn.commit()

    def upsert_match(self, match_id, data):
        basic = data.get("basic") or {}
        stats = data.get("stats") or {}

        actual_stats = stats.get("stats", {}) if isinstance(stats, dict) else {}
        home_xg = self._val(actual_stats, "home", "expected_goals") or \
                  self._val(actual_stats, "home", "xg", "actual")
        away_xg = self._val(actual_stats, "away", "expected_goals") or \
                  self._val(actual_stats, "away", "xg", "actual")

        event_date = basic.get("event_date")
        if event_date:
            try:
                event_date = datetime.fromisoformat(event_date.replace("Z", "+00:00"))
            except Exception:
                event_date = None

        pen = basic.get("penalty_shootout") or {}
        et  = basic.get("extra_time_score") or {}

        weather = basic.get("weather") or {}

        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO matches (
                    id, season_id, league_id, home_team_id, away_team_id,
                    venue_id, referee_id, home_coach_id, away_coach_id,
                    event_date, status, period, current_minute,
                    round_number, round_name, group_name,
                    home_score, away_score, home_score_ht, away_score_ht,
                    home_score_et, away_score_et, home_score_pen, away_score_pen,
                    is_local_derby, is_neutral_ground, travel_distance_km,
                    attendance,
                    weather_code, weather_desc, weather_wind_speed, weather_temp_c,
                    pitch_condition,
                    home_xg_total, away_xg_total,
                    harvested_at
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s,
                    %s, %s, %s, %s,
                    %s,
                    %s, %s,
                    NOW()
                )
                ON CONFLICT (id) DO UPDATE SET
                    league_id        = EXCLUDED.league_id,
                    home_team_id     = EXCLUDED.home_team_id,
                    away_team_id     = EXCLUDED.away_team_id,
                    venue_id         = EXCLUDED.venue_id,
                    referee_id       = EXCLUDED.referee_id,
                    home_coach_id    = EXCLUDED.home_coach_id,
                    away_coach_id    = EXCLUDED.away_coach_id,
                    event_date       = EXCLUDED.event_date,
                    round_number     = EXCLUDED.round_number,
                    round_name       = EXCLUDED.round_name,
                    group_name       = EXCLUDED.group_name,
                    status           = EXCLUDED.status,
                    period           = EXCLUDED.period,
                    current_minute   = EXCLUDED.current_minute,
                    home_score       = EXCLUDED.home_score,
                    away_score       = EXCLUDED.away_score,
                    home_score_ht    = EXCLUDED.home_score_ht,
                    away_score_ht    = EXCLUDED.away_score_ht,
                    home_score_et    = EXCLUDED.home_score_et,
                    away_score_et    = EXCLUDED.away_score_et,
                    home_score_pen   = EXCLUDED.home_score_pen,
                    away_score_pen   = EXCLUDED.away_score_pen,
                    home_xg_total    = EXCLUDED.home_xg_total,
                    away_xg_total    = EXCLUDED.away_xg_total,
                    harvested_at     = NOW()
            """, (
                match_id,
                basic.get("season_id"),
                basic.get("league_id"),
                basic.get("home_team_id"),
                basic.get("away_team_id"),
                basic.get("venue_id"),
                basic.get("referee_id"),
                basic.get("home_coach_id"),
                basic.get("away_coach_id"),
                event_date,
                basic.get("status", "finished"),
                basic.get("period"),
                basic.get("current_minute"),
                basic.get("round_number"),
                basic.get("round_name"),
                basic.get("group_name"),
                basic.get("home_score"),
                basic.get("away_score"),
                basic.get("home_score_ht"),
                basic.get("away_score_ht"),
                et.get("home") if isinstance(et, dict) else None,
                et.get("away") if isinstance(et, dict) else None,
                pen.get("home") if isinstance(pen, dict) else None,
                pen.get("away") if isinstance(pen, dict) else None,
                basic.get("is_local_derby", False),
                basic.get("is_neutral_ground", False),
                basic.get("travel_distance_km"),
                basic.get("attendance"),
                weather.get("code"),
                weather.get("description"),
                weather.get("wind_speed"),
                weather.get("temperature_c"),
                basic.get("pitch_condition"),
                home_xg,
                away_xg,
            ))
        self.conn.commit()

    def upsert_match_events(self, match_id, data):
        basic   = data.get("basic") or {}
        inc_raw = data.get("incidents") or {}
        stats   = data.get("stats") or {}

        incidents = inc_raw.get("incidents", []) if isinstance(inc_raw, dict) else []
        shotmap   = stats.get("shotmap", []) if isinstance(stats, dict) else []

        home_id = basic.get("home_team_id")
        away_id = basic.get("away_team_id")

        rows = []
        for inc in incidents:
            inc_type = (inc.get("type") or "").upper()

            extra = None
            if inc_type == "GOAL" and inc.get("sequence"):
                extra = json.dumps({"sequence": inc["sequence"]})

            if inc_type == "INJURYTIME":
                extra = json.dumps({"length": inc.get("length")})
                inc_type = "INJURY_TIME"

            rows.append((
                match_id,
                home_id if inc.get("is_home") else (away_id if inc.get("is_home") is False else None),
                inc.get("player_id") or inc.get("player_in_id"),
                inc.get("player_out_id"),
                inc_type,
                inc.get("minute"),
                inc.get("added_time") or 0,
                str(inc.get("card_type") or inc.get("goal_type") or inc.get("text") or ""),
                None,   # xg_value (shots handled separately)
                inc.get("is_home"),
                extra,
            ))

        for s in shotmap:
            if s.get("type") == "goal":
                continue
            is_big = (s.get("xg") or 0) > 0.3
            rows.append((
                match_id,
                home_id if s.get("home") else away_id,
                s.get("player_id"),
                None,
                "BIG_CHANCE" if is_big else "SHOT",
                s.get("min"),
                s.get("added") or 0,
                f"Result: {s.get('type')} | Body: {s.get('body')} | Sit: {s.get('sit')}",
                s.get("xg"),
                s.get("home"),
                None,
            ))

        if not rows:
            return

        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM match_events WHERE match_id = %s", (match_id,))
            execute_values(cur, """
                INSERT INTO match_events
                  (match_id, team_id, player_id, player_out_id, type, minute, added_time,
                   description, xg_value, is_home, extra_data)
                VALUES %s
            """, rows)
        self.conn.commit()

    def upsert_shots(self, match_id, data):
        basic  = data.get("basic") or {}
        stats  = data.get("stats") or {}
        shotmap = stats.get("shotmap", []) if isinstance(stats, dict) else []

        home_id = basic.get("home_team_id")
        away_id = basic.get("away_team_id")

        if not shotmap:
            return

        rows = []
        for s in shotmap:
            pos   = s.get("pos") or {}
            gm    = s.get("gm") or {}
            block = s.get("block") or {}
            rows.append((
                match_id,
                s.get("player_id"),
                home_id if s.get("home") else away_id,
                s.get("home"),
                s.get("min"),
                s.get("added") or 0,
                s.get("type"),          # goal, save, miss, block
                s.get("body"),          # right-foot, left-foot, head
                s.get("sit"),           # regular, corner, fast-break, etc.
                s.get("gtype"),         # goal_type (only for goals)
                pos.get("x"),
                pos.get("y"),
                gm.get("x"),
                gm.get("y"),
                gm.get("z"),
                s.get("gml"),           # goal mouth label
                block.get("x"),
                block.get("y"),
                s.get("xg"),
                s.get("xgot"),
            ))

        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM shots WHERE match_id = %s", (match_id,))
            execute_values(cur, """
                INSERT INTO shots (
                    match_id, player_id, team_id, is_home,
                    minute, added_time,
                    shot_type, body_part, situation, goal_type,
                    pos_x, pos_y,
                    gm_x, gm_y, gm_z, gm_label,
                    block_x, block_y,
                    xg, xgot
                ) VALUES %s
            """, rows)
        self.conn.commit()

    def upsert_player_performance(self, match_id, data):
        lineups_raw  = data.get("lineups") or {}
        ps_raw       = data.get("player_stats") or {}

        player_stats = ps_raw.get("player_stats", []) if isinstance(ps_raw, dict) else []
        lineups      = (lineups_raw.get("lineups") or {}) if isinstance(lineups_raw, dict) else {}

        name_map = {}
        for side in ["home", "away"]:
            team_data = lineups.get(side) or {}
            for p in (team_data.get("players") or []) + (team_data.get("substitutes") or []):
                if p and p.get("id"):
                    name_map[p["id"]] = p.get("name")

        rows = []
        for p in player_stats:
            pid = p.get("player_id")
            rows.append((
                match_id, pid, p.get("team_id"),
                name_map.get(pid) or p.get("name"),
                p.get("rating"),
                p.get("minutes_played"),
                p.get("touches", 0) or 0,
                p.get("goals", 0) or 0,
                p.get("goal_assist", 0) or 0,
                p.get("total_shots", 0) or 0,
                p.get("shots_on_target", 0) or 0,
                p.get("expected_goals"),
                p.get("expected_assists"),
                p.get("key_pass", 0) or 0,
                p.get("accurate_pass", 0) or 0,
                p.get("total_pass", 0) or 0,
                p.get("total_long_balls", 0) or 0,
                p.get("accurate_long_balls", 0) or 0,
                p.get("total_cross", 0) or 0,
                p.get("accurate_cross", 0) or 0,
                p.get("total_contest", 0) or 0,
                p.get("won_contest", 0) or 0,
                p.get("duel_won", 0) or 0,
                p.get("duel_lost", 0) or 0,
                p.get("aerial_won", 0) or 0,
                p.get("aerial_lost", 0) or 0,
                p.get("total_tackle", 0) or 0,
                p.get("won_tackle", 0) or 0,
                p.get("interception", 0) or 0,
                p.get("total_clearance", 0) or 0,
                p.get("ball_recovery", 0) or 0,
                p.get("blocked_scoring_attempt", 0) or 0,
                p.get("dispossessed", 0) or 0,
                p.get("possession_lost", 0) or 0,
                p.get("was_fouled", 0) or 0,
                p.get("fouls", 0) or 0,
                p.get("yellow_card", 0) or 0,
                p.get("red_card", 0) or 0,
                p.get("saves", 0) or 0,
                p.get("goals_conceded", 0) or 0,
                p.get("punches", 0) or 0,
            ))

        if not rows:
            return

        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM player_performance WHERE match_id = %s", (match_id,))
            execute_values(cur, """
                INSERT INTO player_performance (
                    match_id, player_id, team_id, player_name,
                    rating, minutes_played, touches,
                    goals, assists, total_shots, shots_on_target,
                    expected_goals, expected_assists,
                    key_passes, accurate_passes, total_passes,
                    total_long_balls, accurate_long_balls,
                    total_cross, accurate_cross,
                    total_contest, won_contest,
                    duels_won, duel_lost, aerial_won, aerial_lost,
                    tackles, won_tackle, interceptions, clearances,
                    ball_recovery, blocked_scoring_attempt,
                    dispossessed, possession_lost, was_fouled, fouls,
                    yellow_card, red_card,
                    saves, goals_conceded, punches
                ) VALUES %s
                ON CONFLICT (match_id, player_id) DO NOTHING
            """, rows)
        self.conn.commit()

    def upsert_team_stats(self, match_id, data):
        basic = data.get("basic") or {}
        stats = data.get("stats") or {}

        actual  = stats.get("stats", {}) if isinstance(stats, dict) else {}
        home_id = basic.get("home_team_id")
        away_id = basic.get("away_team_id")

        period_map = {
            "full_time":   {"home": actual.get("home") or {}, "away": actual.get("away") or {}},
            "first_half":  {"home": self._val(actual, "first_half", "home") or {},
                            "away": self._val(actual, "first_half", "away") or {}},
            "second_half": {"home": self._val(actual, "second_half", "home") or {},
                            "away": self._val(actual, "second_half", "away") or {}},
        }

        rows = []
        for period, sides in period_map.items():
            for side, team_id in [("home", home_id), ("away", away_id)]:
                s = sides.get(side) or {}
                if not s:
                    continue

                xg = s.get("expected_goals")
                if xg is None:
                    xg = self._val(s, "xg", "actual")

                fp = s.get("final_third_phase") or {}

                rows.append((
                    match_id, team_id, period,
                    s.get("ball_possession"),
                    s.get("pass_accuracy_pct"),
                    s.get("accurate_passes"),
                    s.get("passes"),
                    s.get("total_shots"),
                    s.get("shots_on_target"),
                    s.get("shots_off_target"),
                    s.get("shots_inside_box"),
                    s.get("shots_outside_box"),
                    s.get("blocked_shots"),
                    s.get("hit_woodwork"),
                    s.get("big_chances"),
                    s.get("big_chances_scored"),
                    s.get("big_chances_missed"),
                    xg,
                    s.get("goals_prevented"),
                    s.get("corner_kicks"),
                    s.get("free_kicks"),
                    s.get("throw_ins"),
                    s.get("goal_kicks"),
                    s.get("offsides"),
                    self._pct_val(s, "long_balls"),
                    self._pct_total(s, "long_balls"),
                    self._pct_val(s, "crosses"),
                    self._pct_total(s, "crosses"),
                    s.get("through_balls"),
                    s.get("duels"),
                    self._pct_val(s, "aerial_duels"),
                    self._pct_total(s, "aerial_duels"),
                    self._pct_val(s, "ground_duels"),
                    self._pct_total(s, "ground_duels"),
                    s.get("total_tackles"),
                    s.get("tackles_won"),   # percentage
                    s.get("interceptions"),
                    s.get("clearances"),
                    s.get("recoveries"),
                    s.get("dispossessed"),
                    s.get("errors_lead_to_a_shot"),
                    s.get("big_saves"),
                    s.get("goalkeeper_saves"),
                    s.get("total_saves"),
                    s.get("high_claims"),
                    s.get("punches"),
                    s.get("touches_in_penalty_area"),
                    s.get("final_third_entries"),
                    fp.get("value"),         # final_third_passes completed
                    fp.get("total"),         # final_third_passes attempted
                    s.get("fouled_in_final_third"),
                    s.get("attack"),
                    s.get("dangerous_attack"),
                    s.get("fouls"),
                    s.get("yellow_cards"),
                    s.get("red_cards"),
                ))

        if not rows:
            return

        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM team_match_stats WHERE match_id = %s", (match_id,))
            execute_values(cur, """
                INSERT INTO team_match_stats (
                    match_id, team_id, period,
                    possession, pass_accuracy, accurate_passes, total_passes,
                    shots, shots_on_target, shots_off_target, shots_inside_box,
                    shots_outside_box, blocked_shots, hit_woodwork,
                    big_chances, big_chances_scored, big_chances_missed,
                    expected_goals, goals_prevented,
                    corners, free_kicks, throw_ins, goal_kicks, offsides,
                    long_balls_completed, long_balls_attempted,
                    crosses_completed, crosses_attempted, through_balls,
                    total_duels,
                    aerial_duels_won, aerial_duels_total,
                    ground_duels_won, ground_duels_total,
                    total_tackles, tackles_won_pct,
                    interceptions, clearances, recoveries, dispossessed, errors_lead_to_shot,
                    big_saves, goalkeeper_saves, total_saves, high_claims, punches,
                    touches_in_penalty_area, final_third_entries,
                    final_third_passes, final_third_passes_total, fouled_in_final_third,
                    attack, dangerous_attack,
                    fouls, yellow_cards, red_cards
                ) VALUES %s
                ON CONFLICT (match_id, team_id, period) DO NOTHING
            """, rows)
        self.conn.commit()

    def upsert_match_lineup(self, match_id, data):
        lineups_raw = data.get("lineups") or {}
        if not isinstance(lineups_raw, dict):
            return

        lineup_status  = lineups_raw.get("lineup_status", "")
        confirmed      = lineup_status == "confirmed"
        lineups        = (lineups_raw.get("lineups") or {})
        home_id        = lineups.get("home", {}).get("team_id")
        away_id        = lineups.get("away", {}).get("team_id")

        db_name_map = {}
        player_stats_data = data.get("player_stats")
        if isinstance(player_stats_data, dict):
            ps = player_stats_data.get("player_stats") or []
            if isinstance(ps, list):
                match_pids = [stat.get("player_id") for stat in ps if stat.get("player_id")]
                
                if match_pids:
                    with self.conn.cursor() as cur:
                        cur.execute("SELECT id, name, short_name FROM players WHERE id = ANY(%s)", (match_pids,))
                        for pid, pname, pshort in cur.fetchall():
                            
                            pteam = next((s.get("team_id") for s in ps if s.get("player_id") == pid), None)
                            
                            if pteam:
                                if pteam not in db_name_map: db_name_map[pteam] = {}
                                if pname: db_name_map[pteam][pname.lower()] = pid
                                if pshort: db_name_map[pteam][pshort.lower()] = pid

        rows = []
        for is_home, side, team_id in [(True, "home", home_id), (False, "away", away_id)]:
            team_data = lineups.get(side) or {}
            formation = team_data.get("formation")

            for p in (team_data.get("players") or []):
                if p:
                    pid = p.get("id")
                    pname = p.get("name")
                    pshort = p.get("short_name")

                    if not pid and team_id in db_name_map:
                        if pname and pname.lower() in db_name_map[team_id]:
                            pid = db_name_map[team_id][pname.lower()]
                        elif pshort and pshort.lower() in db_name_map[team_id]:
                            pid = db_name_map[team_id][pshort.lower()]
                        elif pshort and ' ' in pshort:
                            last_name = pshort.split(' ', 1)[1].lower()
                            for known_name, k_id in db_name_map[team_id].items():
                                if last_name in known_name:
                                    pid = k_id
                                    break
                    rows.append((
                        match_id, team_id, pid,
                        pname, pshort,
                        p.get("position"), p.get("jersey_number"),
                        True,       # is_starter
                        is_home,
                        formation,
                        confirmed,
                    ))

            for p in (team_data.get("substitutes") or []):
                if p:
                    pid = p.get("id")
                    pname = p.get("name")
                    pshort = p.get("short_name")

                    if not pid and team_id in db_name_map:
                        if pname and pname.lower() in db_name_map[team_id]:
                            pid = db_name_map[team_id][pname.lower()]
                        elif pshort and pshort.lower() in db_name_map[team_id]:
                            pid = db_name_map[team_id][pshort.lower()]
                        elif pshort and ' ' in pshort:
                            last_name = pshort.split(' ', 1)[1].lower()
                            for known_name, k_id in db_name_map[team_id].items():
                                if last_name in known_name:
                                    pid = k_id
                                    break
                    rows.append((
                        match_id, team_id, pid,
                        pname, pshort,
                        p.get("position"), p.get("jersey_number"),
                        False,      # is_starter (substitute)
                        is_home,
                        formation,
                        confirmed,
                    ))

            for p in (team_data.get("players") or []) + (team_data.get("substitutes") or []):
                if p and p.get("id"):
                    with self.conn.cursor() as cur:
                        cur.execute("""
                            INSERT INTO players (id, name, position, team_id, current_jersey_number)
                            VALUES (%s, %s, %s, %s, %s)
                            ON CONFLICT (id) DO UPDATE
                              SET name=EXCLUDED.name,
                                  current_jersey_number=COALESCE(players.current_jersey_number, EXCLUDED.current_jersey_number)
                        """, (p["id"], p.get("name"), p.get("position"), team_id, p.get("jersey_number")))

        if rows:
            with self.conn.cursor() as cur:
                cur.execute("DELETE FROM match_lineups WHERE match_id = %s", (match_id,))
                execute_values(cur, """
                    INSERT INTO match_lineups (
                        match_id, team_id, player_id,
                        player_name, short_name, position, jersey_number,
                        is_starter, is_home, formation, lineup_confirmed
                    ) VALUES %s
                    ON CONFLICT (match_id, player_id) DO NOTHING
                """, rows)
        self.conn.commit()

    def upsert_unavailable_players(self, match_id, data):
        lineups_raw = data.get("lineups") or {}
        if not isinstance(lineups_raw, dict):
            return
        lineups = lineups_raw.get("lineups") or {}

        unavail_raw = lineups_raw.get("unavailable_players") or {}
        if not unavail_raw:
            return

        rows = []
        for side in ["home", "away"]:
            is_home   = (side == "home")
            team_data = (lineups.get(side) or {})
            team_id   = team_data.get("team_id")
            for p in (unavail_raw.get(side) or []):
                if p:
                    rows.append((
                        match_id,
                        p.get("id"),
                        p.get("name"),
                        p.get("short_name"),
                        team_id,
                        is_home,
                        p.get("status"),
                        p.get("reason"),
                    ))

        if rows:
            with self.conn.cursor() as cur:
                cur.execute("DELETE FROM unavailable_players WHERE match_id = %s", (match_id,))
                execute_values(cur, """
                    INSERT INTO unavailable_players (
                        match_id, player_id, player_name, short_name,
                        team_id, is_home, status, reason
                    ) VALUES %s
                """, rows)
            self.conn.commit()

    def upsert_predictions(self, match_id, data):
        pred_raw = data.get("predictions") or {}
        if not isinstance(pred_raw, dict):
            return
        results = pred_raw.get("results") or []
        if not results:
            return

        rows = []
        for pred in results:
            event_info = pred.get("event") or {}
            if event_info.get("id") != match_id:
                continue

            markets = pred.get("markets") or {}
            recs    = pred.get("recommendations") or {}
            model   = pred.get("model") or {}

            mr   = markets.get("match_result") or {}
            xg   = markets.get("expected_goals") or {}
            ou   = markets.get("over_under") or {}
            btts = markets.get("btts") or {}
            sc   = markets.get("score") or {}

            created_str = pred.get("created_at")
            created_at  = None
            if created_str:
                try:
                    created_at = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
                except Exception:
                    pass

            rows.append((
                pred.get("id"),
                match_id,
                created_at,
                mr.get("prob_home"),
                mr.get("prob_draw"),
                mr.get("prob_away"),
                mr.get("predicted"),
                xg.get("home"),
                xg.get("away"),
                ou.get("prob_over_15"),
                ou.get("prob_over_25"),
                ou.get("prob_over_35"),
                btts.get("prob_yes"),
                sc.get("most_likely"),
                model.get("confidence"),
                model.get("version"),
                recs.get("favorite"),
                recs.get("favorite_prob"),
                recs.get("bet_favorite"),
                recs.get("over_15"),
                recs.get("over_25"),
                recs.get("over_35"),
                recs.get("btts"),
                recs.get("winner"),
            ))

        if rows:
            with self.conn.cursor() as cur:
                cur.execute("DELETE FROM match_predictions WHERE match_id = %s", (match_id,))
                execute_values(cur, """
                    INSERT INTO match_predictions (
                        prediction_api_id, match_id, created_at,
                        prob_home, prob_draw, prob_away, predicted_result,
                        pred_xg_home, pred_xg_away,
                        prob_over_15, prob_over_25, prob_over_35,
                        prob_btts, most_likely_score,
                        confidence, model_version,
                        rec_favorite, rec_favorite_prob, rec_bet_favorite,
                        rec_over_15, rec_over_25, rec_over_35, rec_btts, rec_winner
                    ) VALUES %s
                    ON CONFLICT (prediction_api_id) DO NOTHING
                """, rows)
            self.conn.commit()


class Harvester:
    def __init__(self):
        self.api = APIClient()
        self.db  = DBWriter()
        self.cp  = Checkpoint()

    def process_match(self, match_id, season_id=None):
        if self.cp.is_match_done(match_id):
            log.info(f"Match {match_id} already done, skipping.")
            return

        log.info(f"  Harvesting match {match_id}...")
        detail = self.api.get_match_detail(match_id)

        if not detail.get("basic"):
            log.warning(f"  No basic data for match {match_id}, skipping.")
            return

        basic = detail["basic"]

        self.db.upsert_team(
            basic.get("home_team_id"),
            basic.get("home_team", f"Team {basic.get('home_team_id')}"),
        )
        self.db.upsert_team(
            basic.get("away_team_id"),
            basic.get("away_team", f"Team {basic.get('away_team_id')}"),
        )
        if basic.get("home_coach_id"):
            self.db.upsert_coach(basic["home_coach_id"])
        if basic.get("away_coach_id"):
            self.db.upsert_coach(basic["away_coach_id"])
        if basic.get("venue_id"):
            self.db.upsert_venue(basic["venue_id"])
        if basic.get("referee_id"):
            self.db.upsert_referee(basic["referee_id"])

        self.db.upsert_match(match_id, detail)

        self.db.upsert_match_events(match_id, detail)
        self.db.upsert_shots(match_id, detail)
        self.db.upsert_player_performance(match_id, detail)
        self.db.upsert_team_stats(match_id, detail)
        self.db.upsert_match_lineup(match_id, detail)
        self.db.upsert_unavailable_players(match_id, detail)
        self.db.upsert_predictions(match_id, detail)

        self.cp.mark_match(match_id)
        log.info(f"  Match {match_id} done.")

    def run_full(self, only_league_id=None, max_matches=None, current_season_only=True):
        """Harvest all leagues / seasons / finished matches."""
        leagues = self.api.get_leagues()
        log.info(f"Found {len(leagues)} leagues.")

        total = 0
        for league in leagues:
            lid  = league["id"]
            name = league.get("name", f"League {lid}")

            if only_league_id and lid != only_league_id:
                continue

            if self.cp.is_league_done(lid) and not only_league_id:
                log.info(f"League {name} already done, skipping.")
                continue

            log.info(f"Processing league: {name} (id={lid})")
            self.db.upsert_league(league)

            seasons = self.api.get_seasons(lid)
            if not seasons:
                log.info(f"  No seasons found for league {lid}. Attempting to fetch matches directly by league.")
                matches = self.api.get_matches(lid, None, status="finished")
                log.info(f"  Found {len(matches)} finished matches directly.")
                for m in matches:
                    mid = m["id"]
                    self.process_match(mid, None)
                    total += 1
                    if max_matches and total >= max_matches:
                        log.info(f"Reached max_matches={max_matches}, stopping.")
                        self.db.close()
                        return
                continue

            for season in seasons:
                if current_season_only and not season.get("is_current", False):
                    continue

                sid   = season["id"]
                sname = season.get("name", f"Season {sid}")
                log.info(f"  Season: {sname} (id={sid})")

                self.db.upsert_season(season, lid)

                matches = self.api.get_matches(lid, sid, status="finished")
                log.info(f"  Found {len(matches)} finished matches.")

                for m in matches:
                    mid = m["id"]
                    self.process_match(mid, sid)
                    total += 1
                    if max_matches and total >= max_matches:
                        log.info(f"Reached max_matches={max_matches}, stopping.")
                        self.db.close()
                        return

                upcoming = self.api.get_matches(lid, sid, status="notstarted")
                for m in upcoming:
                    mid = m["id"]
                    self.db.upsert_team(
                        m.get("home_team_id"),
                        m.get("home_team", f"Team {m.get('home_team_id')}"),
                    )
                    self.db.upsert_team(
                        m.get("away_team_id"),
                        m.get("away_team", f"Team {m.get('away_team_id')}"),
                    )
                    detail_stub = {
                        "basic": m,
                        "incidents": {}, "stats": {}, "player_stats": {},
                        "lineups": {}, "odds": {}, "predictions": {}
                    }
                    self.db.upsert_match(mid, detail_stub)

            self.cp.mark_league(lid)

        log.info(f"Harvest complete. Total matches processed: {total}")
        self.db.close()

    def run_live(self):
        """Refresh all in-progress matches."""
        log.info("Refreshing live matches...")
        matches = self.api.get_live_matches()
        log.info(f"Found {len(matches)} live matches.")
        for m in matches:
            mid = m["id"]
            log.info(f"  Updating live match {mid}: {m.get('home_team')} vs {m.get('away_team')}")
            if mid in self.cp.data["done_matches"]:
                self.cp.data["done_matches"].remove(mid)
            self.process_match(mid)
        self.db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Football Data Harvester v2")
    parser.add_argument("--league", type=int, help="Only harvest a specific league ID")
    parser.add_argument("--max",    type=int, help="Max matches to harvest")
    parser.add_argument("--live",   action="store_true", help="Refresh live matches only")
    parser.add_argument("--all-seasons", action="store_true", help="Harvest all seasons, not just current")
    parser.add_argument('--aiRun', action='store_true', help='Reduce logging output for AI')
    args = parser.parse_args()

    h = Harvester()

    if args.live:
        h.run_live()
    else:
        h.run_full(
            only_league_id=args.league,
            max_matches=args.max,
            current_season_only=not args.all_seasons,
        )
