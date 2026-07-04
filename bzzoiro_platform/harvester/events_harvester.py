import sys
import os
import argparse
import logging

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harvester.harvest import Harvester, APIClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def harvest_events(start_offset=0, max_records=None, skip_existing=False):
    harvester = Harvester()
    api = APIClient()
    
    limit = 50
    offset = start_offset
    total_processed = 0
    
    existing_match_ids = set()
    if skip_existing:
        with harvester.db.conn.cursor() as cur:
            cur.execute("SELECT id FROM matches")
            existing_match_ids = {row[0] for row in cur.fetchall()}
        log.info(f"Loaded {len(existing_match_ids)} existing match IDs to skip.")

    log.info(f"Starting events harvest at offset {offset}")
    
    while True:
        if max_records and total_processed >= max_records:
            break
            
        url = "/events/"
        params = {"limit": limit, "offset": offset}
        data = api.get(url, params=params)
        
        if not data or not data.get("results"):
            log.info("No more results or error fetching.")
            break
            
        results = data["results"]
        for event in results:
            if max_records and total_processed >= max_records:
                break
                
            match_id = event["id"]
            if skip_existing and match_id in existing_match_ids:
                total_processed += 1
                continue
                
            try:
                harvester.process_match(match_id)
            except Exception as e:
                log.error(f"Error processing match {match_id}: {e}")
                try:
                    harvester.db.conn.rollback()
                except:
                    pass
                
            total_processed += 1
            
        if not data.get("next"):
            break
            
        offset += limit
        log.info(f"Progress: Processed {total_processed} events so far... Next offset: {offset}")

    log.info(f"Finished processing {total_processed} events.")
    harvester.db.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Events Bulk Harvester")
    parser.add_argument("--max", type=int, help="Max events to harvest")
    parser.add_argument("--start-offset", type=int, default=0, help="Initial pagination offset")
    parser.add_argument("--skip-existing", action="store_true", help="Skip processing if match already exists in DB")
    parser.add_argument("--aiRun", action="store_true", help="Reduce logging output for AI")
    args = parser.parse_args()
    
    if args.aiRun:
        pass
        
    harvest_events(start_offset=args.start_offset, max_records=args.max, skip_existing=args.skip_existing)
