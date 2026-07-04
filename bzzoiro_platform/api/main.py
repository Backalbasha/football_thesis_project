"""
FastAPI Backend for the Flashscore-style Football Platform.

Run: py -m uvicorn api.main:app --reload --port 8000
  or from project root: py -m uvicorn bzzoiro_platform.api.main:app --reload --port 8000

Serving strategy:
  - If frontend/dist/index.html exists  → serve the compiled React SPA (production)
  - Else if frontend/index.html exists  → fall back to the legacy HTML files (dev)
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
import websockets
import asyncio

from .routers import matches, leagues, teams, players, managers, ai, venues

app = FastAPI(
    title="Football Platform API",
    description="Flashscore-style football data API powered by sports.bzzoiro",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(matches.router,  prefix="/api/matches",  tags=["Matches"])
app.include_router(leagues.router,  prefix="/api/leagues",  tags=["Leagues"])
app.include_router(teams.router,    prefix="/api/teams",    tags=["Teams"])
app.include_router(players.router,  prefix="/api/players",  tags=["Players"])
app.include_router(managers.router, prefix="/api/managers", tags=["Managers"])
app.include_router(venues.router,   prefix="/api/venues",   tags=["Venues"])
app.include_router(ai.router,       prefix="/api/ai",       tags=["AI"])

@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok", "version": "1.0.0"}

@app.websocket("/ws/live/")
async def websocket_live_proxy(websocket: WebSocket):
    await websocket.accept()
    
    from bzzoiro_platform.harvester.harvest_multithreading import HEADERS
    
    bzzoiro_ws_url = "wss://sports.bzzoiro.com/ws/live/"
    
    try:
        async with websockets.connect(
            bzzoiro_ws_url,
            additional_headers={"Authorization": HEADERS["Authorization"]}
        ) as remote_ws:
            async for message in remote_ws:
                await websocket.send_text(message)
    except websockets.exceptions.ConnectionClosed:
        pass
    except Exception as e:
        print(f"WebSocket Proxy Error: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
DIST_DIR     = FRONTEND_DIR / "dist"

if DIST_DIR.exists() and (DIST_DIR / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_DIR / "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_react(full_path: str):
        """Catch-all: let React Router handle all non-API routes."""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        return FileResponse(str(DIST_DIR / "index.html"))

elif FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/match/{match_id}", include_in_schema=False)
    def serve_match(match_id: int):
        return FileResponse(str(FRONTEND_DIR / "match.html"))

    @app.get("/league/{league_id}", include_in_schema=False)
    def serve_league(league_id: int):
        return FileResponse(str(FRONTEND_DIR / "league.html"))

    @app.get("/team/{team_id}", include_in_schema=False)
    def serve_team(team_id: int):
        return FileResponse(str(FRONTEND_DIR / "team.html"))

    @app.get("/player/{player_id}", include_in_schema=False)
    def serve_player(player_id: int):
        return FileResponse(str(FRONTEND_DIR / "player.html"))

    @app.get("/search", include_in_schema=False)
    def serve_search(q: str = ""):
        return FileResponse(str(FRONTEND_DIR / "search.html"))
