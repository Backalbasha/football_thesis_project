import os
import sys
import math
import psycopg2
import psycopg2.extras
import pandas as pd
from datetime import datetime
from catboost import CatBoostClassifier, CatBoostRegressor
from scipy.stats import poisson
import json
import warnings
from collections import defaultdict

warnings.filterwarnings('ignore')

db_host = "localhost"
db_port = 5432
db_user = "postgres"
import os
from dotenv import load_dotenv
load_dotenv()
db_pass = os.getenv("DB_PASS", "football_db")
db_name = "football_bzzoiro"

TARGET_LEAGUES = [
    'La Liga', 'Chinese Super League', 'Premier League', 'Serie A',
    'MLS', 'Ligue 1', 'Bundesliga', 'Championship', 'Eredivisie',
    'Pro League', 'Allsvenskan', 'Superliga', 'Liga Portugal Betclic', 
    'Ekstraklasa', 'Saudi Pro League', 'Trendyol Super Lig'
]

def connect_db():
    return psycopg2.connect(
        host=db_host, port=db_port, user=db_user, password=db_pass, dbname=db_name,
        cursor_factory=psycopg2.extras.DictCursor
    )

def calculate_xpts(home_xg, away_xg):
    if home_xg is None or away_xg is None: return 1.0, 1.0
    diff = home_xg - away_xg
    if diff > 0.8: return 3.0, 0.0
    elif diff < -0.8: return 0.0, 3.0
    elif diff > 0.3: return 2.0, 0.5
    elif diff < -0.3: return 0.5, 2.0
    return 1.0, 1.0

def build_current_elo(conn):
    print("Computing live Elo snapshot from 1970 to present...")
    cur = conn.cursor()
    cur.execute('''
        SELECT home_team_id, away_team_id, home_score, away_score 
        FROM matches 
        WHERE status = 'finished' AND home_score IS NOT NULL AND away_score IS NOT NULL
        ORDER BY event_date ASC
    ''')
    matches = cur.fetchall()
    
    K = 20
    BASE_ELO = 1500
    elo = {}
    
    for m in matches:
        h, a = m['home_team_id'], m['away_team_id']
        hs, as_ = m['home_score'], m['away_score']
        home_elo = elo.get(h, BASE_ELO)
        away_elo = elo.get(a, BASE_ELO)
        expected_home = 1 / (1 + 10 ** ((away_elo - home_elo) / 400))
        expected_away = 1 - expected_home
        
        if hs > as_: actual_home = 1.0
        elif hs == as_: actual_home = 0.5
        else: actual_home = 0.0
        actual_away = 1.0 - actual_home
        
        mov = abs(hs - as_)
        k_adj = K if mov == 0 else K * math.log(mov + 1.5)
            
        elo[h] = home_elo + k_adj * (actual_home - expected_home)
        elo[a] = away_elo + k_adj * (actual_away - expected_away)
        
    return elo

def get_form(hist, venue=None):
    subset = hist
    if venue == 'home':
        subset = [x for x in hist if x['is_home']]
    elif venue == 'away':
        subset = [x for x in hist if not x['is_home']]
        
    if len(subset) < 3 and venue is not None:
        subset = hist
        
    subset = subset[-5:]
    pts, xpts, gf, ga, xgf, xga = 0, 0, 0, 0, 0, 0
    for x in subset:
        pts += x['pts']
        xpts += x['xpts']
        gf += x['gf']
        ga += x['ga']
        xgf += x['xgf']
        xga += x['xga']
        
    count = len(subset) if subset else 1
    return pts, xpts, gf, ga, xgf/count, xga/count

def run_predictions():
    conn = connect_db()
    elo_map = build_current_elo(conn)
    
    cur = conn.cursor()
    print("Fetching upcoming matches...")
    cur.execute('''
        SELECT m.id, m.event_date, m.home_team_id, m.away_team_id, m.is_neutral_ground, l.id as league_id
        FROM matches m
        JOIN leagues l ON m.league_id = l.id
        WHERE m.status = 'notstarted'
          AND (
              l.name IN %s
              OR l.name LIKE 'Brasileir%%o Serie A'
              OR l.name LIKE 'Segunda Divisi%%n'
          )
    ''', (tuple(TARGET_LEAGUES),))
    upcoming = cur.fetchall()
    
    if not upcoming:
        print("No upcoming matches found in target leagues.")
        return

    involved_teams = set([m['home_team_id'] for m in upcoming] + [m['away_team_id'] for m in upcoming])
    if not involved_teams: 
        return
    
    print("Fetching rolling team histories...")
    cur.execute('''
        SELECT id, event_date, home_team_id, away_team_id, home_score, away_score, home_xg_total, away_xg_total
        FROM matches
        WHERE status = 'finished' AND home_score IS NOT NULL 
          AND (home_team_id = ANY(%s) OR away_team_id = ANY(%s))
        ORDER BY event_date ASC
    ''', (list(involved_teams), list(involved_teams)))
    hist_raw = cur.fetchall()
    
    team_history = defaultdict(list)
    for m in hist_raw:
        h, a = m['home_team_id'], m['away_team_id']
        hs, as_ = m['home_score'], m['away_score']
        hxg, axg = m['home_xg_total'] or 0, m['away_xg_total'] or 0
        h_pts = 3 if hs > as_ else (1 if hs == as_ else 0)
        a_pts = 3 if as_ > hs else (1 if hs == as_ else 0)
        hxpts, axpts = calculate_xpts(hxg, axg)
        
        if h in involved_teams:
            team_history[h].append({
                'date': m['event_date'], 'is_home': True, 'pts': h_pts, 'xpts': hxpts,
                'gf': hs, 'ga': as_, 'xgf': hxg, 'xga': axg
            })
        if a in involved_teams:
            team_history[a].append({
                'date': m['event_date'], 'is_home': False, 'pts': a_pts, 'xpts': axpts,
                'gf': as_, 'ga': hs, 'xgf': axg, 'xga': hxg
            })

    print("Fetching real-time missing players...")
    cur.execute('''
        SELECT u.match_id, u.team_id, p.rating
        FROM unavailable_players u
        JOIN players p ON u.player_id = p.id
        WHERE u.match_id = ANY(%s)
    ''', ([m['id'] for m in upcoming],))
    missing_data = defaultdict(lambda: defaultdict(list))
    for row in cur.fetchall():
        missing_data[row['match_id']][row['team_id']].append(row['rating'] or 50)
        
    def get_missing_value(match_id, team_id):
        ratings = missing_data[match_id][team_id]
        return sum(max(0, r - 60) for r in ratings)

    print("Extracting features...")
    dataset = []
    match_ids = []
    
    for m in upcoming:
        mid, date = m['id'], m['event_date']
        h, a = m['home_team_id'], m['away_team_id']
        
        hist_h = team_history[h]
        hist_a = team_history[a]
        if len(hist_h) < 5 or len(hist_a) < 5:
            continue # Skip matches where teams don't have enough history
            
        e_h, e_a = elo_map.get(h, 1500), elo_map.get(a, 1500)
        h_pts, h_xpts, h_gf, h_ga, h_avg_xgf, h_avg_xga = get_form(hist_h)
        a_pts, a_xpts, a_gf, a_ga, a_avg_xgf, a_avg_xga = get_form(hist_a)
        h_pts_h, h_xpts_h, h_gf_h, h_ga_h, _, _ = get_form(hist_h, 'home')
        a_pts_a, a_xpts_a, a_gf_a, a_ga_a, _, _ = get_form(hist_a, 'away')
        
        last_h_date = hist_h[-1]['date']
        last_a_date = hist_a[-1]['date']
        
        try:
            h_rest = min((date - last_h_date).days, 30)
            a_rest = min((date - last_a_date).days, 30)
        except Exception:
            h_rest, a_rest = 7, 7
            
        row = {
            'league_id': str(m['league_id']),
            'elo_home': round(e_h, 2),
            'elo_away': round(e_a, 2),
            'elo_diff': round(e_h - e_a, 2),
            'h_pts_last5': h_pts,
            'a_pts_last5': a_pts,
            'h_xpts_last5': h_xpts,
            'a_xpts_last5': a_xpts,
            'h_gf_last5': h_gf,
            'a_gf_last5': a_gf,
            'h_ga_last5': h_ga,
            'a_ga_last5': a_ga,
            'h_avg_xgf': round(h_avg_xgf, 3),
            'a_avg_xgf': round(a_avg_xgf, 3),
            'h_avg_xga': round(h_avg_xga, 3),
            'a_avg_xga': round(a_avg_xga, 3),
            'h_pts_last5_home': h_pts_h,
            'a_pts_last5_away': a_pts_a,
            'h_gf_last5_home': h_gf_h,
            'a_gf_last5_away': a_gf_a,
            'h_ga_last5_home': h_ga_h,
            'a_ga_last5_away': a_ga_a,
            'h_rest_days': h_rest,
            'a_rest_days': a_rest,
            'h_missing_severity': get_missing_value(mid, h),
            'a_missing_severity': get_missing_value(mid, a),
            'is_neutral': 1 if m['is_neutral_ground'] else 0,
        }
        dataset.append(row)
        match_ids.append(mid)

    if not dataset:
        print("No upcoming valid matches with enough history.")
        return
        
    df = pd.DataFrame(dataset)
    print(f"Generating predictions for {len(df)} upcoming matches...")
    
    models_dir = os.path.join(os.path.dirname(__file__), 'models')
    
    m_1x2 = CatBoostClassifier().load_model(os.path.join(models_dir, 'club_1x2.cbm'))
    m_ovr = CatBoostClassifier().load_model(os.path.join(models_dir, 'club_over25.cbm'))
    m_btt = CatBoostClassifier().load_model(os.path.join(models_dir, 'club_btts.cbm'))
    m_xgh = CatBoostRegressor().load_model(os.path.join(models_dir, 'club_xg_home.cbm'))
    m_xga = CatBoostRegressor().load_model(os.path.join(models_dir, 'club_xg_away.cbm'))
    
    probs_1x2 = m_1x2.predict_proba(df)
    probs_ovr = m_ovr.predict_proba(df)[:, 1] 
    probs_btt = m_btt.predict_proba(df)[:, 1]
    preds_xgh = m_xgh.predict(df)
    preds_xga = m_xga.predict(df)
    
    classes = list(m_1x2.classes_)
    idx_a = classes.index('A')
    idx_d = classes.index('D')
    idx_h = classes.index('H')
    
    insert_queries = []
    
    for i, mid in enumerate(match_ids):
        p_a = round(float(probs_1x2[i][idx_a]) * 100, 1)
        p_d = round(float(probs_1x2[i][idx_d]) * 100, 1)
        p_h = round(float(probs_1x2[i][idx_h]) * 100, 1)
        p_ovr = round(float(probs_ovr[i]) * 100, 1)
        p_btt = round(float(probs_btt[i]) * 100, 1)
        xgh = round(float(max(0, preds_xgh[i])), 2)
        xga = round(float(max(0, preds_xga[i])), 2)
        
        if p_h >= max(p_a, p_d): res = 'H'
        elif p_a >= max(p_h, p_d): res = 'A'
        else: res = 'D'
        
        grid = {}
        for h_g in range(6):
            for a_g in range(6):
                prob = poisson.pmf(h_g, xgh) * poisson.pmf(a_g, xga)
                grid[f"{h_g}-{a_g}"] = round(float(prob) * 100, 2)
                
        most_likely = max(grid.items(), key=lambda x: x[1])[0]
        
        insert_queries.append({
            'match_id': mid,
            'prob_home': p_h, 'prob_draw': p_d, 'prob_away': p_a,
            'predicted_result': res,
            'pred_xg_home': xgh, 'pred_xg_away': xga,
            'prob_over_25': p_ovr, 'prob_btts': p_btt,
            'most_likely_score': most_likely,
            'score_probabilities': json.dumps(grid),
            'model_version': 'clubs_v3_ai'
        })
    
    print("Writing predictions to the database...")
    
    sql = '''
        INSERT INTO {table} (
            match_id, prob_home, prob_draw, prob_away, predicted_result,
            pred_xg_home, pred_xg_away, prob_over_25, prob_btts,
            most_likely_score, score_probabilities, model_version
        ) VALUES (
            %(match_id)s, %(prob_home)s, %(prob_draw)s, %(prob_away)s, %(predicted_result)s,
            %(pred_xg_home)s, %(pred_xg_away)s, %(prob_over_25)s, %(prob_btts)s,
            %(most_likely_score)s, %(score_probabilities)s, %(model_version)s
        ) ON CONFLICT (match_id) DO UPDATE SET
            prob_home = EXCLUDED.prob_home,
            prob_draw = EXCLUDED.prob_draw,
            prob_away = EXCLUDED.prob_away,
            predicted_result = EXCLUDED.predicted_result,
            pred_xg_home = EXCLUDED.pred_xg_home,
            pred_xg_away = EXCLUDED.pred_xg_away,
            prob_over_25 = EXCLUDED.prob_over_25,
            prob_btts = EXCLUDED.prob_btts,
            most_likely_score = EXCLUDED.most_likely_score,
            score_probabilities = EXCLUDED.score_probabilities,
            model_version = EXCLUDED.model_version
    '''
    
    psycopg2.extras.execute_batch(cur, sql.format(table="predictions_ai"), insert_queries)
    psycopg2.extras.execute_batch(cur, sql.format(table="match_predictions"), insert_queries)
    
    conn.commit()
    print(f"Successfully generated and saved predictions for {len(insert_queries)} upcoming matches!")

if __name__ == "__main__":
    run_predictions()
