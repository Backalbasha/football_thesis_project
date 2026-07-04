"""
Re-harvester script: Finds finished matches in the database that are missing 
team stats, player stats, or lineups (e.g., due to API timeouts), removes them 
from the checkpoint, and runs the harvester on them again.

Run: py bzzoiro_platform/harvester/reharvest_incomplete.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg2
from harvest import Harvester, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASS, log

def get_incomplete_matches():
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT,
        dbname=DB_NAME, user=DB_USER, password=DB_PASS
    )
    
    query = """
        SELECT m.id, m.event_date, ht.name AS home, at.name AS away
        FROM matches m
        JOIN teams ht ON ht.id = m.home_team_id
        JOIN teams at ON at.id = m.away_team_id
        WHERE m.status = 'finished'
          AND (
              NOT EXISTS (SELECT 1 FROM team_match_stats tms WHERE tms.match_id = m.id)
              OR NOT EXISTS (SELECT 1 FROM player_performance pp WHERE pp.match_id = m.id)
              OR NOT EXISTS (SELECT 1 FROM match_lineups ml WHERE ml.match_id = m.id)
          )
        ORDER BY m.event_date DESC
    """
    
    with conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
        
    conn.close()
    return rows

def main():
    incomplete = get_incomplete_matches()
    if not incomplete:
        print("All finished matches in the DB have complete stats and lineups! No incomplete matches found.")
        return
        
    print(f"Found {len(incomplete)} matches with missing stats or lineups:")
    for mid, event_date, home, away in incomplete:
        print(f"  - Match ID {mid}: {home} vs {away} ({event_date})")
        
    print("\nStarting re-harvest process...")
    h = Harvester()
    
    success_count = 0
    for mid, _, home, away in incomplete:
        log.info(f"Re-harvesting match {mid} ({home} vs {away})...")
        
        if mid in h.cp.data.get("done_matches", []):
            h.cp.data["done_matches"].remove(mid)
            h.cp.save()
            
        try:
            h.process_match(mid)
            success_count += 1
        except Exception as e:
            log.error(f"Failed to re-harvest match {mid}: {e}")
            
    print(f"\nRe-harvest complete! Successfully updated {success_count} / {len(incomplete)} matches.")

if __name__ == "__main__":
    main()
