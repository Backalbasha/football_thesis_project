
const BASE = ''  // Vite proxies /api → localhost:8000

async function get(path) {
  const res = await fetch(BASE + path)
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${path}`)
  return res.json()
}

export const fetchLive      = ()       => get('/api/matches/live')
export const fetchUpcoming  = (leagueId, limit = 20) =>
  get(`/api/matches/upcoming?${leagueId ? `league_id=${leagueId}&` : ''}limit=${limit}`)
export const fetchFinished  = (params = {}) => {
  const q = new URLSearchParams(Object.fromEntries(Object.entries(params).filter(([,v]) => v != null)))
  return get(`/api/matches/finished?${q}`)
}
export const fetchMatch  = (id) => get(`/api/matches/${id}`)
export const fetchShots  = (id) => get(`/api/matches/${id}/shots`)
export const fetchH2H    = (t1, t2) => get(`/api/matches/${t1}/h2h/${t2}`)
export const fetchOddsClosing  = (id) => get(`/api/matches/${id}/odds/closing`)
export const fetchOddsTimeline = (id) => get(`/api/matches/${id}/odds/timeline`)
export const fetchOddsLive     = (id) => get(`/api/matches/${id}/odds/live`)
export const fetchMomentum     = (id) => get(`/api/matches/${id}/momentum`)
export const fetchMatchesByDate = (date) => {
  const tzOffset = -new Date().getTimezoneOffset() // getTimezoneOffset returns negative for UTC+
  return get(`/api/matches/by_date?date=${date}&tz_offset=${tzOffset}`)
}


export const fetchLeagues      = ()            => get('/api/leagues/')
export const fetchLeaguesSearch = (search = '', limit = 10) =>
  get(`/api/leagues/?search=${encodeURIComponent(search)}&limit=${limit}`)
export const fetchStandings    = (id, sid)     => get(`/api/leagues/${id}/standings${sid ? `?season_id=${sid}` : ''}`)
export const fetchSeasons      = (id)          => get(`/api/leagues/${id}/seasons`)
export const fetchRounds       = (lid, sid)    => get(`/api/leagues/${lid}/seasons/${sid}/rounds`)
export const fetchSeasonStructure = (lid, sid) => get(`/api/leagues/${lid}/seasons/${sid}/structure`)
export const fetchLeagueMatches = (lid, params = {}) => {
  const q = new URLSearchParams(Object.fromEntries(Object.entries(params).filter(([,v]) => v != null)))
  return get(`/api/leagues/${lid}/matches?${q}`)
}

export const fetchVenues = (search = '', limit = 20) =>
  get(`/api/venues/?search=${encodeURIComponent(search)}&limit=${limit}`)
export const fetchVenue  = (id) => get(`/api/venues/${id}`)


export const fetchTeams = (search = '', limit = 20) =>
  get(`/api/teams/?search=${encodeURIComponent(search)}&limit=${limit}`)
export const fetchTeam  = (id, seasonId = null) =>
  get(`/api/teams/${id}${seasonId ? `?season_id=${seasonId}` : ''}`)
export const fetchTeamSquad = (id) => get(`/api/players/?team_id=${id}&limit=100`)

export const fetchPlayers = (search = '', limit = 20) =>
  get(`/api/players/?search=${encodeURIComponent(search)}&limit=${limit}`)
export const fetchPlayer  = (id) => get(`/api/players/${id}`)

export const fetchManagers = (search = '', limit = 20) =>
  get(`/api/managers/?search=${encodeURIComponent(search)}&limit=${limit}`)
export const fetchManager  = (id) => get(`/api/managers/${id}`)

export const askAI = async (question, timezone) => {
  const res = await fetch('/api/ai/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, timezone })
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export function impliedProb(odds) {
  if (!odds || odds <= 0) return null
  return (1 / parseFloat(odds)) * 100
}

export function formatDate(d, opts = {}) {
  if (!d) return ''
  const ds = d.endsWith('Z') ? d : `${d}Z`;
  return new Date(ds).toLocaleDateString('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric', ...opts
  })
}
export function formatDateTime(d) {
  if (!d) return ''
  const ds = d.endsWith('Z') ? d : `${d}Z`;
  return new Date(ds).toLocaleString('en-GB', {
    weekday: 'short', day: '2-digit', month: 'short',
    hour: '2-digit', minute: '2-digit'
  })
}
export function teamInitials(name = '') {
  return name.split(' ').map(w => w[0]).join('').substring(0, 3).toUpperCase() || '?'
}
export function safeFixed(v, d = 2) {
  return v != null ? parseFloat(v).toFixed(d) : '–'
}
export function formatPosition(pos) {
  if (!pos) return ''
  const m = { 'G': 'Goalkeeper', 'D': 'Defender', 'M': 'Midfielder', 'F': 'Forward' }
  return m[pos.toUpperCase()] || pos
}
