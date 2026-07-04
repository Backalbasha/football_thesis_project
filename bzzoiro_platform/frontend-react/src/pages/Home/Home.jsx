import { useState, useEffect, useCallback } from 'react'
import { Link, useSearchParams, useNavigate } from 'react-router-dom'
import { fetchLeagues, fetchMatchesByDate } from '../../api'
import MatchRow from '../../components/MatchRow/MatchRow'
import { Spinner, EmptyState, Card, ProxyImage } from '../../components/Shared'
import AIAssistant from '../../components/AIAssistant'
import s from './Home.module.css'

const PINNED_LEAGUES = [
  { id: 1,  name: 'Premier League',   icon: '🏆' },
  { id: 3,  name: 'La Liga',          icon: '🏆' },
  { id: 4,  name: 'Serie A',          icon: '🏆' },
  { id: 7,  name: 'Champions League', icon: '⭐' },
]

const getDateOffset = (offset) => {
  const d = new Date()
  d.setDate(d.getDate() + offset)
  const y   = d.getFullYear()
  const m   = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

const formatDate = (dateStr) => {
  const [y, m, d] = dateStr.split('-')
  return new Date(y, m - 1, d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
}

const LIVE_STATUSES = new Set(['inprogress', '1st_half', '2nd_half', 'halftime'])

export default function Home() {
  const [params] = useSearchParams()
  const nav = useNavigate()

  const today        = getDateOffset(0)
  const yesterday    = getDateOffset(-1)
  const tomorrow     = getDateOffset(1)
  const initialDate  = params.get('date') || today

  const [date,      setDate]      = useState(initialDate)
  const [leagues,   setLeagues]   = useState([])
  const [matches,   setMatches]   = useState([])
  const [loading,   setLoading]   = useState(true)
  const [drillLeague, setDrillLeague] = useState(null)

  useEffect(() => {
    nav(date !== today ? `/?date=${date}` : '/', { replace: true })
  }, [date, nav, today])

  useEffect(() => {
    fetchLeagues().then(d => setLeagues(d.leagues || [])).catch(() => {})
  }, [])

  const loadMatches = useCallback(async () => {
    setLoading(true)
    try {
      const data = await fetchMatchesByDate(date)
      setMatches(data.matches || [])
    } catch {
      setMatches([])
    } finally {
      setLoading(false)
    }
  }, [date])

  useEffect(() => { loadMatches() }, [loadMatches])

  useEffect(() => { setDrillLeague(null) }, [date])

  useEffect(() => {
    if (date !== today) return
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl    = `${protocol}//${window.location.host}/ws/live/`
    let ws
    let reconnectTimer

    const connect = () => {
      ws = new WebSocket(wsUrl)
      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          if (data.type === 'event' && data.event) {
            setMatches(prev => {
              const idx = prev.findIndex(m => m.id === data.event.id)
              if (idx === -1) return prev
              const next = [...prev]
              next[idx] = { ...next[idx], ...data.event }
              return next
            })
          }
        } catch {}
      }
      ws.onclose = () => { reconnectTimer = setTimeout(connect, 5000) }
    }

    connect()
    return () => {
      if (ws) { ws.onclose = null; ws.close() }
      if (reconnectTimer) clearTimeout(reconnectTimer)
    }
  }, [date, today])

  const sortedMatches = [...matches].sort((a, b) => {
    const liveA = LIVE_STATUSES.has(a.status) || (a.status || '').includes('half')
    const liveB = LIVE_STATUSES.has(b.status) || (b.status || '').includes('half')
    if (liveA && !liveB) return -1
    if (!liveA && liveB) return 1
    return (new Date(a.event_date).getTime() || 0) - (new Date(b.event_date).getTime() || 0)
  })

  const leagueMap = new Map()
  sortedMatches.forEach(m => {
    const key = m.league_id ?? `str-${m.league}`
    if (!leagueMap.has(key)) {
      leagueMap.set(key, {
        lid:     m.league_id ?? null,
        league:  m.league    ?? 'Unknown League',
        country: m.country   ?? '',
        matches: [],
      })
    }
    leagueMap.get(key).matches.push(m)
  })
  const leagueGroups = Array.from(leagueMap.values())

  const drilledGroup = drillLeague != null
    ? leagueGroups.find(g => g.lid === drillLeague) ?? null
    : null

  return (
    <div className={s.page}>

      {/* ── Left Sidebar ─────────────────────────────── */}
      <aside className={s.sidebar}>
        <div className={s.sidebarCard}>
          <div className={s.sidebarHeader}>Leagues</div>
          <div className={s.leagueList}>

            {/* All Matches shortcut */}
            <Link to="/" className={`${s.leagueItem} ${drillLeague === null && date === today ? s.leagueActive : ''}`}>
              🌍 All Matches
            </Link>

            <div className={s.leagueSectionLabel}>Pinned</div>
            {PINNED_LEAGUES.map(l => (
              <Link key={l.id} to={`/league/${l.id}`} className={s.leagueItem}
                style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <ProxyImage type="league" id={l.id} alt={l.name} fallback={l.icon}
                  style={{ width: 16, height: 16, objectFit: 'contain' }} />
                {l.name}
              </Link>
            ))}

            <div className={s.leagueSectionLabel}>All Leagues</div>
            {leagues.map(l => (
              <Link key={l.id} to={`/league/${l.id}`} className={s.leagueItem}
                style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <ProxyImage type="league" id={l.id} alt={l.name} fallback="🏆"
                  style={{ width: 16, height: 16, objectFit: 'contain' }} />
                {l.name}
              </Link>
            ))}
          </div>
        </div>
      </aside>

      {/* ── Main Feed ────────────────────────────────── */}
      <main className={s.main}>

        {/* Calendar strip */}
        <div className={s.calendarStrip}>
          <button className={date === yesterday ? s.activeDate : ''} onClick={() => setDate(yesterday)}>
            Yesterday<span className={s.calDate}>{formatDate(yesterday)}</span>
          </button>
          <button className={date === today ? s.activeDate : ''} onClick={() => setDate(today)}>
            TODAY<span className={s.calDate}>{formatDate(today)}</span>
          </button>
          <button className={date === tomorrow ? s.activeDate : ''} onClick={() => setDate(tomorrow)}>
            Tomorrow<span className={s.calDate}>{formatDate(tomorrow)}</span>
          </button>
          <button className={s.calDatePicker}>
            📅&nbsp;<input type="date" value={date} onChange={e => setDate(e.target.value)} />
          </button>
        </div>

        {/* Loading */}
        {loading && <div className={s.spinnerWrap}><Spinner /></div>}

        {/* Empty */}
        {!loading && sortedMatches.length === 0 && (
          <Card>
            <EmptyState emoji="📭" title="No matches on this date"
              text="Try selecting a different date from the calendar." />
          </Card>
        )}

        {/* ── Drill-down: single league ─────────────── */}
        {!loading && drilledGroup && (
          <>
            {/* Back header */}
            <div className={s.drillHeader}>
              <button className={s.backBtn} onClick={() => setDrillLeague(null)}>
                ← All Leagues
              </button>
              <div className={s.drillLeagueName}>
                {drilledGroup.lid &&
                  <ProxyImage type="league" id={drilledGroup.lid} alt={drilledGroup.league} fallback="🏆"
                    style={{ width: 22, height: 22, objectFit: 'contain' }} />}
                <span>{drilledGroup.league}</span>
                {drilledGroup.country && <span className={s.drillCountry}>{drilledGroup.country}</span>}
              </div>
              {drilledGroup.lid &&
                <Link to={`/league/${drilledGroup.lid}`} className={s.standingsLink}>
                  Standings ↗
                </Link>}
            </div>

            {/* Match rows */}
            <div className={s.matchCard}>
              {drilledGroup.matches.map(m => <MatchRow key={m.id} match={m} compact />)}
            </div>
          </>
        )}

        {/* ── League list overview ──────────────────── */}
        {!loading && !drilledGroup && leagueGroups.map(group => (
          <div key={group.lid ?? group.league} className={s.leagueCard}
            onClick={() => setDrillLeague(group.lid)}>

            <div className={s.leagueCardLeft}>
              <div className={s.leagueCardIcon}>
                {group.lid
                  ? <ProxyImage type="league" id={group.lid} alt={group.league} fallback="🏆"
                      style={{ width: 28, height: 28, objectFit: 'contain' }} />
                  : <span style={{ fontSize: '1.2rem' }}>🏆</span>}
              </div>
              <div className={s.leagueCardText}>
                <span className={s.leagueCardName}>{group.league}</span>
                {group.country && <span className={s.leagueCardCountry}>{group.country}</span>}
              </div>
            </div>

            <div className={s.leagueCardRight}>
              {/* Live indicator if any match in this league is live */}
              {group.matches.some(m => LIVE_STATUSES.has(m.status) || (m.status || '').includes('half')) && (
                <span className={s.liveTag}>LIVE</span>
              )}
              <span className={s.matchCount}>{group.matches.length}</span>
              {group.lid &&
                <Link to={`/league/${group.lid}`} className={s.leagueCardStandings}
                  onClick={e => e.stopPropagation()}>
                  ↗
                </Link>}
              <span className={s.chevron}>›</span>
            </div>
          </div>
        ))}
      </main>

      {/* ── Right Sidebar: AI ─────────────────────── */}
      <aside className={s.rightCol}>
        <AIAssistant isDocked={true} />
      </aside>
    </div>
  )
}
