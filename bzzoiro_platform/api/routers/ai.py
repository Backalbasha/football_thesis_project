from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import requests
from ..database import query

router = APIRouter()

OLLAMA_API_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5-coder:14b"

SCHEMA_PROMPT = """
You are a highly strict AI assistant for a Football data platform. You have access to a PostgreSQL database with 5 powerful pre-joined views:

--- SECTION A: SCHEMA ---
-- v_ai_matches:
-- match_id, event_date, status, home_score, away_score, home_team, away_team, league_name, season_name, round_name

-- v_ai_player_stats:
-- match_id, event_date, home_team, away_team, player_name, date_of_birth, nationality, market_value_eur, position, status, is_starter, goals, assists, rating

-- v_ai_match_events:
-- match_id, event_date, home_team, away_team, event_type, minute, description, player_name, event_team_name

-- v_ai_player_transfers:
-- player_name, date_of_birth, nationality, transfer_date, from_team_name, to_team_name, fee, transfer_type

-- v_ai_player_career_stats:
-- player_name, date_of_birth, nationality, season, team_name, competition_name, matches, goals, assists, yellow_cards, red_cards

--- SECTION B: RULES ---
- Always use ILIKE for name matching, never use =
- Player names are stored as "F. Lastname" (e.g. "L. Messi") — match on lastname only
- status = 'finished' for played matches, status = 'notstarted' for upcoming
- Dates are stored in UTC in the event_date column
- Never use SELECT *, always name the columns explicitly
- Avoid SELECT DISTINCT if you are using ORDER BY on a different column, as PostgreSQL will reject it.
- Use LIMIT to cap results unless the user asks for everything
- If filtering by season, use ILIKE '%2023/24%' style patterns
- When the user asks about a team, use ILIKE '%teamname%' on home_team or away_team
- Always wrap SQL in triple backticks with sql tag: ```sql ... ```
- You MUST generate SQL for ALL football questions. The ONLY time you should output NO_SQL is for purely casual greetings or non-sports questions (e.g. hello, recipes).

--- SECTION C: EXAMPLES ---
Q: How many goals did Messi score this season?
A:
```sql
SELECT SUM(goals) AS total_goals
FROM v_ai_player_career_stats
WHERE player_name ILIKE '%Messi%'
  AND season ILIKE '%2024/25%';
```

Q: Which team scored the most home goals in the 2023/24 season?
A:
```sql
SELECT home_team, SUM(home_score) AS total_home_goals
FROM v_ai_matches
WHERE season_name ILIKE '%2023/24%'
  AND status = 'finished'
GROUP BY home_team
ORDER BY total_home_goals DESC
LIMIT 1;
```

Q: What are the upcoming matches for Real Madrid?
A:
```sql
SELECT home_team, away_team, event_date, league_name
FROM v_ai_matches
WHERE (home_team ILIKE '%Real Madrid%' OR away_team ILIKE '%Real Madrid%')
  AND status = 'notstarted'
ORDER BY event_date ASC
LIMIT 10;
```

Q: How many yellow cards did Messi receive across all seasons?
A:
```sql
SELECT COUNT(*) AS yellow_cards
FROM v_ai_match_events
WHERE player_name ILIKE '%Messi%'
  AND event_type ILIKE '%yellow%';
```

Q: What team does Lionel Messi play for?
A:
```sql
SELECT to_team_name
FROM v_ai_player_transfers
WHERE player_name ILIKE '%Messi%'
ORDER BY transfer_date DESC LIMIT 1;
```
"""

class ChatRequest(BaseModel):
    question: str
    timezone: str = "UTC"

class ChatResponse(BaseModel):
    sql_query: str
    db_result: list
    answer: str
    retries: list = []

def generate_ollama_response(prompt: str) -> str:
    """Helper to call local Ollama API."""
    try:
        response = requests.post(OLLAMA_API_URL, json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_thread": 4  # Limit CPU threads so the PC doesn't freeze
            }
        }, timeout=120)
        response.raise_for_status()
        return response.json().get("response", "").strip()
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Ollama connection error: {str(e)}. Make sure Ollama is running.")

def get_view_hint(question: str) -> str:
    q = question.lower()
    if any(w in q for w in ["transfer", "signed", "moved to", "joined"]):
        return "The most relevant view for this question is v_ai_player_transfers."
    if any(w in q for w in ["career", "total goals", "all seasons", "career stats"]):
        return "The most relevant view for this question is v_ai_player_career_stats."
    if any(w in q for w in ["goal", "card", "substitut", "event", "scored", "assist"]):
        return "The most relevant view for this question is v_ai_match_events."
    if any(w in q for w in ["player", "stat", "shot", "pass", "dribble", "xg"]):
        return "The most relevant view for this question is v_ai_player_stats."
    return "The most relevant view for this question is v_ai_matches."

import re

@router.post("/chat", response_model=ChatResponse)
def ask_ai(request: ChatRequest):
    import zoneinfo
    from datetime import datetime
    try:
        user_tz = zoneinfo.ZoneInfo(request.timezone)
        current_time_str = datetime.now(user_tz).strftime("%Y-%m-%d %I:%M %p")
    except Exception:
        current_time_str = "Unknown"

    name_hint = ""
    potential_names = re.findall(r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)', request.question)
    for name in potential_names:
        if name.lower() not in ["who", "what", "where", "when", "why", "how", "the", "a", "an", "is", "are", "was", "were"]:
            try:
                db_name = query(f"SELECT player_name FROM v_ai_player_stats WHERE player_name ILIKE '%{name}%' AND market_value_eur IS NOT NULL ORDER BY market_value_eur DESC LIMIT 1")
                if db_name and len(db_name) > 0:
                    found_name = db_name[0]['player_name']
                    name_hint = f"\nNote: The player '{name}' is stored as '{found_name}' in the database. Use this exact name."
                    break
            except Exception:
                pass

    view_hint = get_view_hint(request.question)
    full_prompt = f"{SCHEMA_PROMPT}\n\nCRITICAL CONTEXT: The current date and time is {current_time_str}. Use this to understand if events (like tournaments or matches) are in the past or future.\n{name_hint}\n{view_hint}\n\nQuestion: {request.question}"
    
    MAX_RETRIES = 3
    current_prompt = full_prompt
    last_error = None
    db_result = []
    generated_sql = ""
    retry_history = []

    for attempt in range(MAX_RETRIES):
        generated_sql_raw = generate_ollama_response(current_prompt)

        if "NO_SQL" in generated_sql_raw.upper():
            print("================ AI DECIDED: NO SQL NEEDED ================")
            
            import zoneinfo
            from datetime import datetime
            try:
                user_tz = zoneinfo.ZoneInfo(request.timezone)
                current_time_str = datetime.now(user_tz).strftime("%Y-%m-%d %I:%M %p")
            except Exception:
                current_time_str = "Unknown"

            format_prompt = f"The current date and time is: {current_time_str}. The user said: '{request.question}'. Respond conversationally as a helpful AI football assistant."
            human_answer = generate_ollama_response(format_prompt)
            return ChatResponse(sql_query="None", db_result=[], answer=human_answer)

        sql_match = re.search(r"```sql(.*?)```", generated_sql_raw, re.IGNORECASE | re.DOTALL)
        if sql_match:
            generated_sql = sql_match.group(1).strip()
        else:
            upper_raw = generated_sql_raw.upper()
            idx = upper_raw.find("SELECT")
            if idx != -1:
                generated_sql = generated_sql_raw[idx:].strip()
            else:
                generated_sql = generated_sql_raw.strip()

        print(f"================ AI SQL GENERATED (Attempt {attempt+1}) ================")
        print(generated_sql)
        print("==================================================")

        if not generated_sql.upper().startswith("SELECT"):
            last_error = "Generated query is not a SELECT statement. You must strictly output only SELECT queries."
            retry_history.append(f"SQL: {generated_sql} | Error: {last_error}")
            print(f"Attempt {attempt+1} Failed: {last_error}")
            current_prompt += f"\n\nYou generated this SQL:\n```sql\n{generated_sql}\n```\nIt failed with this error: {last_error}\nPlease fix the SQL and return ONLY the corrected PostgreSQL query wrapped in ```sql backticks."
            continue

        try:
            db_result = query(generated_sql)
            print(f"DB Result Length: {len(db_result)} rows")
            
            if len(db_result) == 0 and attempt < MAX_RETRIES - 1:
                last_error = "The query executed successfully but returned 0 rows."
                retry_history.append(f"SQL: {generated_sql} | Error: {last_error}")
                print(f"Attempt {attempt+1} Failed: {last_error}")
                current_prompt += f"\n\nYou generated this SQL:\n```sql\n{generated_sql}\n```\n{last_error} This likely means the filter conditions are too strict. Consider: using ILIKE instead of =, checking the status value, removing or relaxing date/season filters, or matching on partial name. Rewrite the SQL to return results."
                continue
                
            break  # Success! Break out of the retry loop.
        except Exception as e:
            last_error = str(e)
            retry_history.append(f"SQL: {generated_sql} | Error: {last_error}")
            print(f"Attempt {attempt+1} Failed: {last_error}")
            current_prompt += f"\n\nYou generated this SQL:\n```sql\n{generated_sql}\n```\nIt failed with this PostgreSQL database error: {last_error}\nPlease fix the SQL and return ONLY the corrected PostgreSQL query wrapped in ```sql backticks."
            continue
    else:
        raise HTTPException(status_code=400, detail=f"Database execution failed after {MAX_RETRIES} attempts. Last AI error: {last_error}")

    import zoneinfo
    from datetime import datetime
    try:
        user_tz = zoneinfo.ZoneInfo(request.timezone)
        utc_tz = zoneinfo.ZoneInfo("UTC")
        for row in db_result:
            for key, value in row.items():
                if isinstance(value, datetime):
                    if value.tzinfo is None:
                        value = value.replace(tzinfo=utc_tz)
                    row[key] = value.astimezone(user_tz).strftime("%Y-%m-%d %I:%M %p")
                elif isinstance(value, str) and "T" in value:
                    try:
                        dt = datetime.fromisoformat(value.replace("Z", ""))
                        dt = dt.replace(tzinfo=utc_tz)
                        row[key] = dt.astimezone(user_tz).strftime("%Y-%m-%d %I:%M %p")
                    except ValueError:
                        pass
    except Exception as tz_err:
        print(f"Timezone conversion skipped: {tz_err}")

    current_time_str = datetime.now(user_tz).strftime("%Y-%m-%d %I:%M %p")
    format_prompt = f"""
The user asked: "{request.question}"
The database returned this JSON result: {db_result}

The current date and time is: {current_time_str}. Use this to understand if events are in the past or future.
The dates and times in the JSON result have ALREADY been converted to the user's local timezone.
If the JSON result is empty [], it means no records matched the query in the database. In that case, gently tell the user that you couldn't find any matching data.
Otherwise, reply with a short, friendly, natural language answer based ONLY on this result. Do not mention SQL or databases.

CRITICAL RULES FOR ANSWERING:
1. You are a SOCCER (association football) assistant. NEVER use American football terms (like quarters, touchdowns, receivers).
2. ONLY use the information provided in the JSON result. NEVER hallucinate or invent fake game events, scores, or play-by-plays.
3. If the user's question lacks context, do not make up a story. Just summarize the JSON result.
4. If the JSON result contains dates and times, explicitly mention the date (Month and Day) alongside the time.
"""
    human_answer = generate_ollama_response(format_prompt)

    return ChatResponse(
        sql_query=generated_sql,
        db_result=db_result,
        answer=human_answer,
        retries=retry_history
    )
