import os
import sys
import csv
import math
import psycopg2
import psycopg2.extras
from datetime import datetime
from collections import defaultdict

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
    """
    Calculate Expected Points (xPts) for a match based on xG difference.
    A superior alternative to raw points for identifying true form.
    """
    if home_xg is None or away_xg is None:
        return 1.0, 1.0
        
    diff = home_xg - away_xg
    if diff > 0.8:
        return 3.0, 0.0
    elif diff < -0.8:
        return 0.0, 3.0
    elif diff > 0.3:
        return 2.0, 0.5
    elif diff < -0.3:
        return 0.5, 2.0
    else:
        return 1.0, 1.0

def build_elo(conn):
    print("Computing Margin-of-Victory Adjusted Elo ratings on ALL historical matches...")
    cur = conn.cursor()
    cur.execute('''
        SELECT id, home_team_id, away_team_id, home_score, away_score 
        FROM matches 
        WHERE status = 'finished' AND home_score IS NOT NULL AND away_score IS NOT NULL
        ORDER BY event_date ASC
    ''')
    matches = cur.fetchall()
    
    K = 20
    BASE_ELO = 1500
    elo = {}
    elo_before = {}
    
    for m in matches:
        mid, h, a = m['id'], m['home_team_id'], m['away_team_id']
        hs, as_ = m['home_score'], m['away_score']
        
        home_elo = elo.get(h, BASE_ELO)
        away_elo = elo.get(a, BASE_ELO)
        elo_before[mid] = (home_elo, away_elo)
        
        expected_home = 1 / (1 + 10 ** ((away_elo - home_elo) / 400))
        expected_away = 1 - expected_home
        
        if hs > as_:
            actual_home = 1.0
        elif hs == as_:
            actual_home = 0.5
        else:
            actual_home = 0.0
        actual_away = 1.0 - actual_home
        
        mov = abs(hs - as_)
        if mov == 0:
            k_adj = K
        else:
            k_adj = K * math.log(mov + 1.5)
            
        elo[h] = home_elo + k_adj * (actual_home - expected_home)
        elo[a] = away_elo + k_adj * (actual_away - expected_away)
        
    return elo_before

def extract_features():
    conn = connect_db()
    elo_before = build_elo(conn)
    
    print("Fetching high-quality training matches with xG...")
    cur = conn.cursor()
    
    cur.execute('''
        SELECT 
            m.id, m.event_date, m.home_team_id, m.away_team_id,
            m.home_score, m.away_score, m.home_xg_total, m.away_xg_total,
            m.is_neutral_ground, m.referee_id, l.id as league_id, l.name as league_name
        FROM matches m
        JOIN leagues l ON m.league_id = l.id
        WHERE m.status = 'finished'
          AND m.home_xg_total IS NOT NULL
          AND m.away_xg_total IS NOT NULL
          AND (
              l.name IN %s
              OR l.name LIKE 'Brasileir%%o Serie A'
              OR l.name LIKE 'Segunda Divisi%%n'
          )
        ORDER BY m.event_date ASC
    ''', (tuple(TARGET_LEAGUES),))
    
    matches = cur.fetchall()
    
    print("Pre-fetching unavailable players severity scores...")
    cur.execute('''
        SELECT u.match_id, u.team_id, p.market_value_eur, p.rating
        FROM unavailable_players u
        JOIN players p ON u.player_id = p.id
    ''')
    missing_data = defaultdict(lambda: defaultdict(list))
    for row in cur.fetchall():
        missing_data[row['match_id']][row['team_id']].append({
            'val': row['market_value_eur'] or 0,
            'rating': row['rating'] or 50
        })
        
    team_history = defaultdict(list)
    dataset = []
    
    print("Building rolling form features...")
    for m in matches:
        mid, date = m['id'], m['event_date']
        h, a = m['home_team_id'], m['away_team_id']
        hs, as_ = m['home_score'], m['away_score']
        h_xg, a_xg = float(m['home_xg_total']), float(m['away_xg_total'])
        
        if len(team_history[h]) >= 5 and len(team_history[a]) >= 5:
            e_h, e_a = elo_before.get(mid, (1500, 1500))
            
            def get_form(hist, venue=None):
                subset = hist
                if venue == 'home':
                    subset = [x for x in hist if x['is_home']]
                elif venue == 'away':
                    subset = [x for x in hist if not x['is_home']]
                    
                if len(subset) < 3 and venue is not None:
                    subset = hist
                    
                subset = subset[-5:] # exactly the last 5
                
                pts, xpts, gf, ga, xgf, xga = 0, 0, 0, 0, 0, 0
                for x in subset:
                    pts += x['pts']
                    xpts += x['xpts']
                    gf += x['gf']
                    ga += x['ga']
                    xgf += x['xgf']
                    xga += x['xga']
                    
                count = len(subset)
                return pts, xpts, gf, ga, xgf/count, xga/count
                
            h_pts, h_xpts, h_gf, h_ga, h_avg_xgf, h_avg_xga = get_form(team_history[h])
            a_pts, a_xpts, a_gf, a_ga, a_avg_xgf, a_avg_xga = get_form(team_history[a])
            
            h_pts_h, h_xpts_h, h_gf_h, h_ga_h, _, _ = get_form(team_history[h], venue='home')
            a_pts_a, a_xpts_a, a_gf_a, a_ga_a, _, _ = get_form(team_history[a], venue='away')
            
            last_h_date = team_history[h][-1]['date']
            last_a_date = team_history[a][-1]['date']
            h_rest = min((date - last_h_date).days, 30)
            a_rest = min((date - last_a_date).days, 30)
            
            def get_missing_value(match_id, team_id):
                players = missing_data[match_id][team_id]
                val = sum(max(0, p['rating'] - 60) for p in players)
                return val
                
            h_missing_val = get_missing_value(mid, h)
            a_missing_val = get_missing_value(mid, a)
            
            target_1x2 = 'H' if hs > as_ else ('D' if hs == as_ else 'A')
            target_over25 = 1 if (hs + as_) > 2 else 0
            target_btts = 1 if (hs > 0 and as_ > 0) else 0
            
            row = {
                'match_id': mid,
                'event_date': date,
                'league_id': m['league_id'],
                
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
                
                'h_missing_severity': h_missing_val,
                'a_missing_severity': a_missing_val,
                
                'is_neutral': 1 if m['is_neutral_ground'] else 0,
                
                'target_1x2': target_1x2,
                'target_over25': target_over25,
                'target_btts': target_btts,
                'target_xg_home': h_xg,
                'target_xg_away': a_xg
            }
            dataset.append(row)
            
        h_pts_earned = 3 if hs > as_ else (1 if hs == as_ else 0)
        a_pts_earned = 3 if as_ > hs else (1 if hs == as_ else 0)
        
        hxpts, axpts = calculate_xpts(h_xg, a_xg)
        
        team_history[h].append({
            'date': date, 'is_home': True, 
            'pts': h_pts_earned, 'xpts': hxpts,
            'gf': hs, 'ga': as_, 'xgf': h_xg, 'xga': a_xg
        })
        team_history[a].append({
            'date': date, 'is_home': False, 
            'pts': a_pts_earned, 'xpts': axpts,
            'gf': as_, 'ga': hs, 'xgf': a_xg, 'xga': h_xg
        })
        
    print(f"Dataset compiled successfully: {len(dataset)} valid training rows generated.")
    
    csv_file = 'features_clubs_v3.csv'
    if not dataset:
        print("Error: No matches generated. Check your target leagues or database connection.")
        return
        
    keys = dataset[0].keys()
    with open(csv_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(dataset)
        
    print(f"Successfully saved AI training dataset to: {csv_file}")

if __name__ == "__main__":
    extract_features()
