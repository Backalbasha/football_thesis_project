import { useState, useEffect, useRef } from 'react'
import { Link, useNavigate, Outlet, useLocation } from 'react-router-dom'
import { fetchTeams, fetchPlayers, fetchLeaguesSearch, fetchManagers } from '../../api'
import AIAssistant from '../AIAssistant'
import { ProxyImage } from '../Shared'
import s from './Layout.module.css'

export default function Layout() {
  const [query, setQuery]     = useState('')
  const [results, setResults] = useState({ teams: [], players: [], leagues: [], managers: [] })
  const [open, setOpen]       = useState(false)
  const timerRef = useRef(null)
  const wrapRef  = useRef(null)
  const nav      = useNavigate()
  const location = useLocation()

  useEffect(() => {
    if (query.length < 2) { setOpen(false); return }
    clearTimeout(timerRef.current)
    timerRef.current = setTimeout(async () => {
      try {
        const [td, pd, ld, md] = await Promise.all([
          fetchTeams(query, 4),
          fetchPlayers(query, 4),
          fetchLeaguesSearch(query, 4),
          fetchManagers(query, 4),
        ])
        setResults({
          teams:    td?.teams    || [],
          players:  pd?.players  || [],
          leagues:  ld?.leagues  || [],
          managers: md?.managers || [],
        })
        setOpen(true)
      } catch {
        setResults({ teams: [], players: [], leagues: [], managers: [] })
      }
    }, 280)
    return () => clearTimeout(timerRef.current)
  }, [query])

  useEffect(() => {
    const handler = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const goSearch = (e) => {
    e.preventDefault()
    if (query.trim()) {
      nav(`/search?q=${encodeURIComponent(query.trim())}`)
      setOpen(false)
    }
  }

  const hasResults = results.teams.length > 0 || results.players.length > 0
    || results.leagues.length > 0 || results.managers.length > 0

  return (
    <>
      <nav className={s.navbar}>
        <div className={s.inner}>
          <Link to="/" className={s.logo}>⚽ <span>Football</span>Hub</Link>
          {location.pathname !== '/' && (
            <button className={s.backBtn} onClick={() => nav(-1)}>&#8592; Back</button>
          )}
          <div className={s.searchWrap} ref={wrapRef}>
            <form onSubmit={goSearch} className={s.searchForm}>
              <input
                className={s.searchInput}
                placeholder="🔍  Search teams, players, leagues…"
                value={query}
                onChange={e => setQuery(e.target.value)}
                onFocus={() => query.length >= 2 && setOpen(true)}
                autoComplete="off"
              />
            </form>
            {open && (
              <div className={s.dropdown}>
                {!hasResults && (
                  <div className={s.dropdownEmpty}>No results for "{query}"</div>
                )}

                {results.leagues.length > 0 && (
                  <div className={s.dropdownSection}>
                    <div className={s.dropdownLabel}>🏆 Competitions</div>
                    {results.leagues.map(l => (
                      <Link key={l.id} to={`/league/${l.id}`} className={s.dropdownItem} onClick={() => setOpen(false)}>
                        <div className={s.dropdownIcon}>
                          <ProxyImage type="league" id={l.id} alt={l.name} fallback="🏆" style={{width:'100%',height:'100%',objectFit:'contain',padding:2}} />
                        </div>
                        <span className={s.dropdownName}>{l.name}</span>
                        <span className={s.dropdownMeta}>{l.country || ''}</span>
                      </Link>
                    ))}
                  </div>
                )}

                {results.teams.length > 0 && (
                  <div className={s.dropdownSection}>
                    <div className={s.dropdownLabel}>🛡 Teams</div>
                    {results.teams.map(t => (
                      <Link key={t.id} to={`/team/${t.id}`} className={s.dropdownItem} onClick={() => setOpen(false)}>
                        <div className={s.dropdownIcon}>
                          <ProxyImage type="team" id={t.id} alt={t.name} fallback={t.name.substring(0,3).toUpperCase()} style={{width:'100%',height:'100%',objectFit:'contain',padding:2}} />
                        </div>
                        <span className={s.dropdownName}>{t.name}</span>
                        <span className={s.dropdownMeta}>{t.country || ''}</span>
                      </Link>
                    ))}
                  </div>
                )}

                {results.players.length > 0 && (
                  <div className={s.dropdownSection}>
                    <div className={s.dropdownLabel}>👟 Players</div>
                    {results.players.map(p => (
                      <Link key={p.id} to={`/player/${p.id}`} className={s.dropdownItem} onClick={() => setOpen(false)}>
                        <div className={s.dropdownIcon}>
                          <ProxyImage type="player" id={p.id} alt={p.name} fallback="👤" style={{width:'100%',height:'100%',objectFit:'cover',borderRadius:'50%'}} />
                        </div>
                        <span className={s.dropdownName}>{p.name}</span>
                        <span className={s.dropdownMeta}>{p.team_name || ''}</span>
                      </Link>
                    ))}
                  </div>
                )}

                {results.managers.length > 0 && (
                  <div className={s.dropdownSection}>
                    <div className={s.dropdownLabel}>👔 Managers</div>
                    {results.managers.map(m => (
                      <Link key={m.id} to={`/manager/${m.id}`} className={s.dropdownItem} onClick={() => setOpen(false)}>
                        <div className={s.dropdownIcon}>
                          <ProxyImage type="manager" id={m.id} alt={m.name} fallback="👔" style={{width:'100%',height:'100%',objectFit:'cover',borderRadius:'50%'}} />
                        </div>
                        <span className={s.dropdownName}>{m.name}</span>
                        <span className={s.dropdownMeta}>{m.current_team_name || m.country || ''}</span>
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </nav>
      <Outlet key={location.pathname} />
      {location.pathname !== '/' && <AIAssistant />}
    </>
  )
}
