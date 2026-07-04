-- ============================================================
-- PostgreSQL Schema for Project Fotbal (bzzoiro platform)
-- VERSION 2 — Expanded with all available API fields
-- ============================================================
-- Run with: py db/setup.py
-- ============================================================

-- Drop all tables in reverse dependency order (safe re-run)
DROP TABLE IF EXISTS social_items CASCADE;
DROP TABLE IF EXISTS bookmakers CASCADE;
DROP TABLE IF EXISTS team_fixtures CASCADE;
DROP TABLE IF EXISTS referee_matches CASCADE;
DROP TABLE IF EXISTS manager_matches CASCADE;
DROP TABLE IF EXISTS manager_career CASCADE;
DROP TABLE IF EXISTS player_national_team CASCADE;
DROP TABLE IF EXISTS player_career_stats CASCADE;
DROP TABLE IF EXISTS player_transfers CASCADE;
DROP TABLE IF EXISTS match_predictions CASCADE;
DROP TABLE IF EXISTS match_odds_in_game CASCADE;
DROP TABLE IF EXISTS match_odds_prematch CASCADE;
DROP TABLE IF EXISTS match_odds_closing CASCADE;
DROP TABLE IF EXISTS shots CASCADE;
DROP TABLE IF EXISTS unavailable_players CASCADE;
DROP TABLE IF EXISTS match_lineups CASCADE;
DROP TABLE IF EXISTS team_match_stats CASCADE;
DROP TABLE IF EXISTS player_performance CASCADE;
DROP TABLE IF EXISTS match_events CASCADE;
DROP TABLE IF EXISTS matches CASCADE;
DROP TABLE IF EXISTS players CASCADE;
DROP TABLE IF EXISTS coaches CASCADE;
DROP TABLE IF EXISTS teams CASCADE;
DROP TABLE IF EXISTS seasons CASCADE;
DROP TABLE IF EXISTS leagues CASCADE;
DROP TABLE IF EXISTS venues CASCADE;
DROP TABLE IF EXISTS referees CASCADE;

-- ============================================================
-- 1. VENUES
-- ============================================================
CREATE TABLE venues (
    id          INTEGER PRIMARY KEY,
    name        VARCHAR(200),
    city        VARCHAR(100),
    country     VARCHAR(100),
    capacity    INTEGER,
    country_code VARCHAR(10),
    latitude    NUMERIC(10, 6),
    longitude   NUMERIC(10, 6),
    pitch_length_m INTEGER,
    pitch_width_m INTEGER,
    built_year  INTEGER,
    home_team_id INTEGER
);

-- ============================================================
-- 2. REFEREES
-- ============================================================
CREATE TABLE referees (
    id              INTEGER PRIMARY KEY,
    name            VARCHAR(200),
    country         VARCHAR(100),
    birthdate       DATE,
    matches_officiated INTEGER,
    total_yellow_cards INTEGER,
    total_red_cards    INTEGER,
    yellow_per_game NUMERIC(5,2),
    red_per_game    NUMERIC(5,2),
    avg_goals_per_match NUMERIC(5,2),
    avg_fouls_per_match NUMERIC(5,2),
    career_games    INTEGER,
    career_yellow_cards INTEGER,
    career_red_cards INTEGER
);

-- ============================================================
-- 3. COACHES
-- ============================================================
CREATE TABLE coaches (
    id                  INTEGER PRIMARY KEY,
    name                VARCHAR(200) NOT NULL,
    short_name          VARCHAR(100),
    country             VARCHAR(100),
    tactical_profile    VARCHAR(100),
    preferred_formation VARCHAR(50),
    current_team_id     INTEGER,
    matches_total       INTEGER,
    wins                INTEGER,
    draws               INTEGER,
    losses              INTEGER,
    win_pct             NUMERIC(5,2),
    avg_goals_scored    NUMERIC(5,2),
    avg_goals_conceded  NUMERIC(5,2),
    avg_possession      NUMERIC(5,2),
    clean_sheet_pct     NUMERIC(5,2),
    btts_pct            NUMERIC(5,2),
    over_25_pct         NUMERIC(5,2),
    stats_updated_at    TIMESTAMP,
    created_at          TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 4. LEAGUES
-- ============================================================
CREATE TABLE leagues (
    id          INTEGER PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    country     VARCHAR(100),
    is_women    BOOLEAN DEFAULT FALSE,
    is_active   BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 5. SEASONS
-- ============================================================
CREATE TABLE seasons (
    id          INTEGER PRIMARY KEY,
    league_id   INTEGER NOT NULL REFERENCES leagues(id) ON DELETE CASCADE,
    name        VARCHAR(100),
    year        VARCHAR(20),
    start_date  DATE,
    end_date    DATE,
    is_current  BOOLEAN DEFAULT FALSE,
    created_at  TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_seasons_league ON seasons(league_id);

-- ============================================================
-- 6. TEAMS
-- ============================================================
CREATE TABLE teams (
    id              INTEGER PRIMARY KEY,
    name            VARCHAR(200) NOT NULL,
    short_name      VARCHAR(50),
    country         VARCHAR(100),
    venue_id        INTEGER REFERENCES venues(id),
    foundation_year INTEGER,
    logo_url        VARCHAR(500),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 7. PLAYERS
-- ============================================================
CREATE TABLE players (
    id              INTEGER PRIMARY KEY,
    name            VARCHAR(200),
    short_name      VARCHAR(100),
    nationality     VARCHAR(100),
    position        VARCHAR(50),
    specific_position VARCHAR(50),
    team_id         INTEGER REFERENCES teams(id),
    national_team_id INTEGER REFERENCES teams(id),
    date_of_birth   DATE,
    height_cm       INTEGER,
    weight_kg       INTEGER,
    preferred_foot  VARCHAR(20),
    current_jersey_number INTEGER,
    market_value_eur BIGINT,
    rating          INTEGER,
    potential       VARCHAR(20),
    attr_attacking  INTEGER,
    attr_technical  INTEGER,
    attr_tactical   INTEGER,
    attr_defending  INTEGER,
    attr_creativity INTEGER,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_players_team ON players(team_id);

-- ============================================================
-- 8. MATCHES
-- ============================================================
CREATE TABLE matches (
    id                  INTEGER PRIMARY KEY,
    season_id           INTEGER REFERENCES seasons(id) ON DELETE CASCADE,
    league_id           INTEGER REFERENCES leagues(id),
    home_team_id        INTEGER REFERENCES teams(id),
    away_team_id        INTEGER REFERENCES teams(id),
    venue_id            INTEGER REFERENCES venues(id),
    referee_id          INTEGER REFERENCES referees(id),
    -- Coaches (no FK, stored as IDs for flexibility)
    home_coach_id       INTEGER,
    away_coach_id       INTEGER,
    -- Scheduling
    event_date          TIMESTAMP,
    status              VARCHAR(30),        -- finished, inprogress, notstarted
    period              VARCHAR(10),        -- FT, HT, 1H, 2H, ET, PEN
    current_minute      INTEGER,
    round_number        INTEGER,
    round_name          VARCHAR(100),
    group_name          VARCHAR(100),
    -- Scores
    home_score          INTEGER,
    away_score          INTEGER,
    home_score_ht       INTEGER,            
    away_score_ht       INTEGER,
    home_score_et       INTEGER,            
    away_score_et       INTEGER,
    home_score_pen      INTEGER,            
    away_score_pen      INTEGER,
    -- Context
    is_local_derby      BOOLEAN DEFAULT FALSE,
    is_neutral_ground   BOOLEAN DEFAULT FALSE,
    travel_distance_km  INTEGER,
    attendance          INTEGER,
    -- Weather (full)
    weather_code        INTEGER,
    weather_desc        VARCHAR(200),
    weather_wind_speed  NUMERIC(6,2),
    weather_temp_c      NUMERIC(5,2),
    pitch_condition     INTEGER,
    -- xG Summary
    home_xg_total       NUMERIC(5,3),
    away_xg_total       NUMERIC(5,3),

    -- Metadata
    harvested_at        TIMESTAMP DEFAULT NOW(),
    created_at          TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_matches_season   ON matches(season_id);
CREATE INDEX idx_matches_home     ON matches(home_team_id);
CREATE INDEX idx_matches_away     ON matches(away_team_id);
CREATE INDEX idx_matches_date     ON matches(event_date);
CREATE INDEX idx_matches_status   ON matches(status);

-- ============================================================
-- 8b. MATCH MOMENTUM (minute-by-minute pressure chart)
-- ============================================================
CREATE TABLE match_momentum (
    id                SERIAL PRIMARY KEY,
    match_id          INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE UNIQUE,
    data              JSONB NOT NULL
);

-- ============================================================
-- 9. MATCH LINEUPS
-- ============================================================
CREATE TABLE match_lineups (
    id                SERIAL PRIMARY KEY,
    match_id          INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    team_id           INTEGER REFERENCES teams(id),
    player_id         INTEGER,
    player_name       VARCHAR(200),
    short_name        VARCHAR(100),
    position          VARCHAR(50),
    jersey_number     INTEGER,
    is_starter        BOOLEAN DEFAULT TRUE,
    is_home           BOOLEAN,
    formation         VARCHAR(20),          -- e.g. "4-2-3-1"
    lineup_confirmed  BOOLEAN DEFAULT FALSE,
    UNIQUE(match_id, player_id)
);
CREATE INDEX idx_lineups_match  ON match_lineups(match_id);
CREATE INDEX idx_lineups_team   ON match_lineups(team_id);
CREATE INDEX idx_lineups_player ON match_lineups(player_id);

-- ============================================================
-- 10. UNAVAILABLE PLAYERS
-- ============================================================
CREATE TABLE unavailable_players (
    id          SERIAL PRIMARY KEY,
    match_id    INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    player_id   INTEGER,
    player_name VARCHAR(200),
    short_name  VARCHAR(100),
    team_id     INTEGER REFERENCES teams(id),
    is_home     BOOLEAN,
    status      VARCHAR(50),                -- injured, suspended
    reason      VARCHAR(200)                -- "Knee Injury", "Suspended", etc.
);
CREATE INDEX idx_unavail_match ON unavailable_players(match_id);

-- ============================================================
-- 11. MATCH EVENTS
-- ============================================================
CREATE TABLE match_events (
    id            SERIAL PRIMARY KEY,
    match_id      INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    team_id       INTEGER REFERENCES teams(id),
    player_id     INTEGER,
    player_out_id INTEGER,                  -- For substitutions: player who left
    type          VARCHAR(30) NOT NULL,     -- GOAL, YELLOW_CARD, RED_CARD, SUBSTITUTION, VAR, SHOT, BIG_CHANCE, PERIOD, INJURY_TIME
    minute        INTEGER,
    added_time    INTEGER DEFAULT 0,
    description   TEXT,
    xg_value      NUMERIC(5,3),
    is_home       BOOLEAN,
    extra_data    JSONB                     -- Goal sequences, injury time lengths, etc.
);
CREATE INDEX idx_events_match ON match_events(match_id);
CREATE INDEX idx_events_type  ON match_events(type);

-- ============================================================
-- 12. SHOTS
-- ============================================================
CREATE TABLE shots (
    id          SERIAL PRIMARY KEY,
    match_id    INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    player_id   INTEGER,
    team_id     INTEGER REFERENCES teams(id),
    is_home     BOOLEAN,
    minute      INTEGER,
    added_time  INTEGER DEFAULT 0,
    -- Shot outcome
    shot_type   VARCHAR(20),                -- goal, save, miss, block
    body_part   VARCHAR(20),                -- right-foot, left-foot, head
    situation   VARCHAR(30),                -- regular, corner, fast-break, throw-in-set-piece, assisted, penalty
    goal_type   VARCHAR(20),                -- regular, penalty, own-goal (goals only)
    -- Shot position on pitch (% coordinates)
    pos_x       NUMERIC(6,2),
    pos_y       NUMERIC(6,2),
    -- Goal mouth position
    gm_x        NUMERIC(6,2),
    gm_y        NUMERIC(6,2),
    gm_z        NUMERIC(6,2),
    gm_label    VARCHAR(30),                -- low-left, high-right, close-high, etc.
    -- Block position (if blocked)
    block_x     NUMERIC(6,2),
    block_y     NUMERIC(6,2),
    -- xG values
    xg          NUMERIC(6,4),
    xgot        NUMERIC(6,4)                -- xG on target (null for misses/blocks)
);
CREATE INDEX idx_shots_match  ON shots(match_id);
CREATE INDEX idx_shots_player ON shots(player_id);
CREATE INDEX idx_shots_type   ON shots(shot_type);

-- ============================================================
-- 13. PLAYER PERFORMANCE
-- ============================================================
CREATE TABLE player_performance (
    id                      SERIAL PRIMARY KEY,
    match_id                INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    player_id               INTEGER NOT NULL,
    team_id                 INTEGER REFERENCES teams(id),
    player_name             VARCHAR(200),
    rating                  NUMERIC(4,2),
    minutes_played          INTEGER,
    touches                 INTEGER DEFAULT 0,
    -- Attack
    goals                   INTEGER DEFAULT 0,
    assists                 INTEGER DEFAULT 0,
    total_shots             INTEGER DEFAULT 0,
    shots_on_target         INTEGER DEFAULT 0,
    expected_goals          NUMERIC(6,4),
    expected_assists        NUMERIC(6,4),
    -- Passing
    key_passes              INTEGER DEFAULT 0,
    accurate_passes         INTEGER DEFAULT 0,
    total_passes            INTEGER DEFAULT 0,
    total_long_balls        INTEGER DEFAULT 0,
    accurate_long_balls     INTEGER DEFAULT 0,
    total_cross             INTEGER DEFAULT 0,
    accurate_cross          INTEGER DEFAULT 0,
    -- Dribbles & Contests
    total_contest           INTEGER DEFAULT 0,
    won_contest             INTEGER DEFAULT 0,
    -- Duels
    duels_won               INTEGER DEFAULT 0,
    duel_lost               INTEGER DEFAULT 0,
    aerial_won              INTEGER DEFAULT 0,
    aerial_lost             INTEGER DEFAULT 0,
    -- Defence
    tackles                 INTEGER DEFAULT 0,
    won_tackle              INTEGER DEFAULT 0,
    interceptions           INTEGER DEFAULT 0,
    clearances              INTEGER DEFAULT 0,
    ball_recovery           INTEGER DEFAULT 0,
    blocked_scoring_attempt INTEGER DEFAULT 0,
    -- Discipline
    dispossessed            INTEGER DEFAULT 0,
    possession_lost         INTEGER DEFAULT 0,
    was_fouled              INTEGER DEFAULT 0,
    fouls                   INTEGER DEFAULT 0,
    yellow_card             INTEGER DEFAULT 0,
    red_card                INTEGER DEFAULT 0,
    -- GK specific
    saves                   INTEGER DEFAULT 0,
    goals_conceded          INTEGER DEFAULT 0,
    punches                 INTEGER DEFAULT 0,
    UNIQUE(match_id, player_id)
);
CREATE INDEX idx_player_perf_match  ON player_performance(match_id);
CREATE INDEX idx_player_perf_player ON player_performance(player_id);

-- ============================================================
-- 14. TEAM MATCH STATS
-- ============================================================
CREATE TABLE team_match_stats (
    id                      SERIAL PRIMARY KEY,
    match_id                INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    team_id                 INTEGER REFERENCES teams(id),
    period                  VARCHAR(15) NOT NULL,   -- full_time, first_half, second_half
    -- Possession & basic
    possession              NUMERIC(5,2),
    pass_accuracy           NUMERIC(5,2),
    accurate_passes         INTEGER,
    total_passes            INTEGER,
    -- Shots
    shots                   INTEGER,
    shots_on_target         INTEGER,
    shots_off_target        INTEGER,
    shots_inside_box        INTEGER,
    shots_outside_box       INTEGER,
    blocked_shots           INTEGER,
    hit_woodwork            INTEGER,
    -- Chances
    big_chances             INTEGER,
    big_chances_scored      INTEGER,
    big_chances_missed      INTEGER,
    -- xG
    expected_goals          NUMERIC(5,3),
    goals_prevented         NUMERIC(5,3),           -- GK metric (can be negative)
    -- Set pieces
    corners                 INTEGER,
    free_kicks              INTEGER,
    throw_ins               INTEGER,
    goal_kicks              INTEGER,
    offsides                INTEGER,
    -- Advanced passing
    long_balls_completed    INTEGER,
    long_balls_attempted    INTEGER,
    crosses_completed       INTEGER,
    crosses_attempted       INTEGER,
    through_balls           INTEGER,
    -- Duels
    total_duels             INTEGER,
    aerial_duels_won        INTEGER,
    aerial_duels_total      INTEGER,
    ground_duels_won        INTEGER,
    ground_duels_total      INTEGER,
    total_tackles           INTEGER,
    tackles_won_pct         NUMERIC(5,2),
    -- Defence
    interceptions           INTEGER,
    clearances              INTEGER,
    recoveries              INTEGER,
    dispossessed            INTEGER,
    errors_lead_to_shot     INTEGER,
    -- GK
    big_saves               INTEGER,
    goalkeeper_saves        INTEGER,
    total_saves             INTEGER,
    high_claims             INTEGER,
    punches                 INTEGER,
    -- Attacking zones
    touches_in_penalty_area INTEGER,
    final_third_entries     INTEGER,
    final_third_passes      INTEGER,
    final_third_passes_total INTEGER,
    fouled_in_final_third   INTEGER,
    -- Pressure / live stats
    attack                  INTEGER,
    dangerous_attack        INTEGER,
    -- Discipline
    fouls                   INTEGER,
    yellow_cards            INTEGER,
    red_cards               INTEGER,
    UNIQUE(match_id, team_id, period)
);
CREATE INDEX idx_team_stats_match ON team_match_stats(match_id);
CREATE INDEX idx_team_stats_team  ON team_match_stats(team_id);

-- ============================================================
-- 15. MATCH PREDICTIONS
-- ============================================================
CREATE TABLE match_predictions (
    id                  SERIAL PRIMARY KEY,
    prediction_api_id   INTEGER UNIQUE,
    match_id            INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    created_at          TIMESTAMP,
    -- Win probabilities
    prob_home           NUMERIC(5,2),
    prob_draw           NUMERIC(5,2),
    prob_away           NUMERIC(5,2),
    predicted_result    VARCHAR(1),         -- H, D, A
    -- xG prediction
    pred_xg_home        NUMERIC(5,2),
    pred_xg_away        NUMERIC(5,2),
    -- Over/Under
    prob_over_15        NUMERIC(5,2),
    prob_over_25        NUMERIC(5,2),
    prob_over_35        NUMERIC(5,2),
    -- BTTS
    prob_btts           NUMERIC(5,2),
    -- Score prediction
    most_likely_score   VARCHAR(10),
    -- Model metadata
    confidence          NUMERIC(5,4),
    model_version       VARCHAR(20),
    -- Recommendations
    rec_favorite        VARCHAR(1),
    rec_favorite_prob   NUMERIC(5,2),
    rec_bet_favorite    BOOLEAN,
    rec_over_15         BOOLEAN,
    rec_over_25         BOOLEAN,
    rec_over_35         BOOLEAN,
    rec_btts            BOOLEAN,
    rec_winner          BOOLEAN,
    fetched_at          TIMESTAMP DEFAULT NOW(),
    score_probabilities JSONB
);
CREATE INDEX idx_predictions_match ON match_predictions(match_id);

-- ============================================================
-- 15b. AI MATCH PREDICTIONS
-- ============================================================
CREATE TABLE predictions_ai (
    id                  SERIAL PRIMARY KEY,
    prediction_api_id   INTEGER UNIQUE,
    match_id            INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    created_at          TIMESTAMP DEFAULT NOW(),
    -- Win probabilities
    prob_home           NUMERIC(5,2),
    prob_draw           NUMERIC(5,2),
    prob_away           NUMERIC(5,2),
    predicted_result    VARCHAR(1),         -- H, D, A
    -- xG prediction
    pred_xg_home        NUMERIC(5,2),
    pred_xg_away        NUMERIC(5,2),
    -- Over/Under
    prob_over_15        NUMERIC(5,2),
    prob_over_25        NUMERIC(5,2),
    prob_over_35        NUMERIC(5,2),
    -- BTTS
    prob_btts           NUMERIC(5,2),
    -- Score prediction
    most_likely_score   VARCHAR(10),
    -- Model metadata
    confidence          NUMERIC(5,4),
    model_version       VARCHAR(20),
    -- Recommendations
    rec_favorite        VARCHAR(1),
    rec_favorite_prob   NUMERIC(5,2),
    rec_bet_favorite    BOOLEAN,
    rec_over_15         BOOLEAN,
    rec_over_25         BOOLEAN,
    rec_over_35         BOOLEAN,
    rec_btts            BOOLEAN,
    rec_winner          BOOLEAN,
    fetched_at          TIMESTAMP DEFAULT NOW(),
    score_probabilities JSONB
);
CREATE INDEX idx_predictions_ai_match ON predictions_ai(match_id);

-- ============================================================
-- 16. EVENTS ODDS (JSONB storage for all odds)
-- ============================================================
CREATE TABLE events_odds (
    mod_id       INTEGER PRIMARY KEY,
    bsd_id       INTEGER,
    sport        VARCHAR(50),
    home_team    VARCHAR(200),
    away_team    VARCHAR(200),
    league       VARCHAR(200),
    kickoff_utc  TIMESTAMP,
    status       VARCHAR(50),
    odds         JSONB,
    fetched_at   TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_events_odds_bsd ON events_odds(bsd_id);


-- ============================================================
-- 19. PLAYER TRANSFERS
-- ============================================================
CREATE TABLE player_transfers (
    id SERIAL PRIMARY KEY,
    player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
    transfer_date DATE,
    from_team_id INTEGER,
    from_team_name VARCHAR(200),
    to_team_id INTEGER,
    to_team_name VARCHAR(200),
    type VARCHAR(50),
    fee VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_transfers_player ON player_transfers(player_id);

-- ============================================================
-- 20. PLAYER CAREER STATS
-- ============================================================
CREATE TABLE player_career_stats (
    id SERIAL PRIMARY KEY,
    player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
    season VARCHAR(50),
    team_id INTEGER,
    team_name VARCHAR(200),
    competition_name VARCHAR(200),
    matches INTEGER,
    goals INTEGER,
    assists INTEGER,
    yellow_cards INTEGER,
    red_cards INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_career_player ON player_career_stats(player_id);

-- ============================================================
-- 21. PLAYER NATIONAL TEAM
-- ============================================================
CREATE TABLE player_national_team (
    id SERIAL PRIMARY KEY,
    player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
    national_team_id INTEGER,
    national_team_name VARCHAR(200),
    caps INTEGER,
    goals INTEGER,
    debut_date DATE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(player_id, national_team_id)
);

-- ============================================================
-- 22. MANAGER CAREER
-- ============================================================
CREATE TABLE manager_career (
    id SERIAL PRIMARY KEY,
    manager_id INTEGER REFERENCES coaches(id) ON DELETE CASCADE,
    team_id INTEGER,
    team_name VARCHAR(200),
    start_date DATE,
    end_date DATE,
    matches INTEGER,
    trophies INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_manager_career_manager ON manager_career(manager_id);

-- ============================================================
-- 23. MANAGER MATCHES
-- ============================================================
CREATE TABLE manager_matches (
    id SERIAL PRIMARY KEY,
    manager_id INTEGER REFERENCES coaches(id) ON DELETE CASCADE,
    match_id INTEGER,
    team_name VARCHAR(200),
    opponent_name VARCHAR(200),
    event_date TIMESTAMP,
    result VARCHAR(10),
    score VARCHAR(20),
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_manager_matches_manager ON manager_matches(manager_id);

-- ============================================================
-- 24. REFEREE MATCHES
-- ============================================================
CREATE TABLE referee_matches (
    id SERIAL PRIMARY KEY,
    referee_id INTEGER REFERENCES referees(id) ON DELETE CASCADE,
    match_id INTEGER,
    home_team VARCHAR(200),
    away_team VARCHAR(200),
    event_date TIMESTAMP,
    yellow_cards INTEGER,
    red_cards INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_referee_matches_ref ON referee_matches(referee_id);

-- ============================================================
-- 25. TEAM FIXTURES
-- ============================================================
CREATE TABLE team_fixtures (
    id SERIAL PRIMARY KEY,
    team_id INTEGER REFERENCES teams(id) ON DELETE CASCADE,
    match_id INTEGER,
    opponent_id INTEGER,
    opponent_name VARCHAR(200),
    event_date TIMESTAMP,
    competition_name VARCHAR(200),
    is_home BOOLEAN,
    created_at TIMESTAMP DEFAULT NOW()
);
CREATE INDEX idx_team_fixtures_team ON team_fixtures(team_id);

-- ============================================================
-- 26. BOOKMAKERS
-- ============================================================
CREATE TABLE bookmakers (
    slug VARCHAR(100) PRIMARY KEY,
    name VARCHAR(200),
    created_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 27. SOCIAL ITEMS
-- ============================================================
CREATE TABLE social_items (
    id BIGINT PRIMARY KEY,
    type VARCHAR(50),
    url VARCHAR(500),
    text TEXT,
    title VARCHAR(500),
    thumbnail VARCHAR(500),
    account_handle VARCHAR(200),
    account_name VARCHAR(200),
    published_at TIMESTAMP,
    linked_teams JSONB,
    linked_players JSONB,
    linked_managers JSONB,
    linked_events JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);
