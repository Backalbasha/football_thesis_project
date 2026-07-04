import { useState, useEffect } from 'react'
import { useSearchParams, Link, useNavigate } from 'react-router-dom'
import { fetchTeams, fetchPlayers, fetchLeaguesSearch, fetchManagers, fetchVenues } from '../../api'
import { Spinner, EmptyState, Card, CardHeader, ProxyImage } from '../../components/Shared'
import s from './Search.module.css'

function CountBadge({ n }) {
  return (
    <span style={{background:'var(--accent-glow)',color:'var(--accent)',fontSize:'0.68rem',padding:'2px 8px',borderRadius:10,fontWeight:600}}>
      {n}
    </span>
  )
}

export default function Search() {
  const [params]   = useSearchParams()
  const q          = params.get('q') || ''
  const nav        = useNavigate()
  const [query, setQuery] = useState(q)
  const [teams, setTeams]       = useState([])
  const [players, setPlayers]   = useState([])
  const [leagues, setLeagues]   = useState([])
  const [managers, setManagers] = useState([])
  const [venues, setVenues]     = useState([])
  const [loading, setLoading]   = useState(false)
  const [error, setError]       = useState(false)

  useEffect(() => { setQuery(q) }, [q])

  useEffect(() => {
    document.title = `Search: ${q} – FootballHub`
    if (!q) return
    setLoading(true)
    Promise.all([
      fetchTeams(q, 30),
      fetchPlayers(q, 30),
      fetchLeaguesSearch(q, 20),
      fetchManagers(q, 20),
      fetchVenues(q, 20),
    ])
      .then(([td, pd, ld, md, vd]) => {
        setTeams(td.teams || [])
        setPlayers(pd.players || [])
        setLeagues(ld.leagues || [])
        setManagers(md.managers || [])
        setVenues(vd.venues || [])
      })
      .catch(() => setError(true))
      .finally(() => setLoading(false))
  }, [q])

  const submit = (e) => {
    e.preventDefault()
    if (query.trim()) nav(`/search?q=${encodeURIComponent(query.trim())}`)
  }

  return (
    <div className={s.page}>
      <div className={s.header}>
        <h1 className={s.title}>Search Results {q && <span className={s.query}>"{q}"</span>}</h1>
        <form onSubmit={submit} className={s.form}>
          <input
            className={s.input}
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Search teams, players, leagues, managers…"
          />
          <button type="submit" className={s.btn}>Search</button>
        </form>
      </div>

      {loading && <Card><Spinner /></Card>}
      
      {!loading && error && (
        <Card><EmptyState emoji="⚠️" title="Search failed" text="There was an error fetching the search results. Please try again." /></Card>
      )}

      {!loading && !error && !q && (
        <Card><EmptyState emoji="🔍" title="Start typing to search" text="Search for teams, players, competitions, managers, or stadiums." /></Card>
      )}

      {!loading && !error && q && (
        <>
          {/* Competitions / Leagues */}
          <Card>
            <CardHeader>
              Competitions <CountBadge n={leagues.length} />
            </CardHeader>
            {!leagues.length
              ? <EmptyState emoji="🏆" title={`No competitions for "${q}"`} />
              : <div style={{overflowX:'auto'}}>
                  <table className={s.table}>
                    <thead><tr><th></th><th>Competition</th><th>Country</th></tr></thead>
                    <tbody>
                      {leagues.map(l => (
                        <tr key={l.id} onClick={() => nav(`/league/${l.id}`)} style={{cursor:'pointer'}}>
                          <td style={{width: 40}}><ProxyImage type="league" id={l.id} fallback={<div className={s.initials} style={{fontSize:'1rem',background:'var(--accent-glow)'}}>🏆</div>} style={{width:24,height:24,objectFit:'contain'}} /></td>
                          <td className={s.nameCell}>
                            <Link to={`/league/${l.id}`} onClick={e=>e.stopPropagation()}>{l.name}</Link>
                          </td>
                          <td>{l.country || '–'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
            }
          </Card>

          {/* Teams */}
          <Card>
            <CardHeader>
              Teams <CountBadge n={teams.length} />
            </CardHeader>
            {!teams.length
              ? <EmptyState emoji="🏟" title={`No teams for "${q}"`} />
              : <div style={{overflowX:'auto'}}>
                  <table className={s.table}>
                    <thead><tr><th></th><th>Team</th><th>Country</th><th>Short</th></tr></thead>
                    <tbody>
                      {teams.map(t => (
                        <tr key={t.id} onClick={() => nav(`/team/${t.id}`)} style={{cursor:'pointer'}}>
                          <td style={{width: 40}}><ProxyImage type="team" id={t.id} fallback={<div className={s.initials}>{t.name.substring(0,3).toUpperCase()}</div>} style={{width:24,height:24,objectFit:'contain'}} /></td>
                          <td className={s.nameCell}>
                            <Link to={`/team/${t.id}`} onClick={e=>e.stopPropagation()}>{t.name}</Link>
                          </td>
                          <td>{t.country || '–'}</td>
                          <td>{t.short_name || '–'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
            }
          </Card>

          {/* Players */}
          <Card>
            <CardHeader>
              Players <CountBadge n={players.length} />
            </CardHeader>
            {!players.length
              ? <EmptyState emoji="👤" title={`No players for "${q}"`} />
              : <div style={{overflowX:'auto'}}>
                  <table className={s.table}>
                    <thead><tr><th></th><th>Player</th><th>Team</th><th>Position</th><th>Nationality</th></tr></thead>
                    <tbody>
                      {players.map(p => (
                        <tr key={p.id} onClick={() => nav(`/player/${p.id}`)} style={{cursor:'pointer'}}>
                          <td style={{width: 40}}><ProxyImage type="player" id={p.id} fallback={<div className={s.initials} style={{background:'var(--accent-glow)'}}>👤</div>} style={{width:24,height:24,borderRadius:'50%',objectFit:'cover'}} /></td>
                          <td className={s.nameCell}>
                            <Link to={`/player/${p.id}`} onClick={e=>e.stopPropagation()}>{p.name}</Link>
                          </td>
                          <td>{p.team_name
                            ? <Link to={`/team/${p.team_id}`} onClick={e=>e.stopPropagation()} style={{color:'var(--accent)'}}>{p.team_name}</Link>
                            : '–'}
                          </td>
                          <td><span className={s.posBadge}>{p.position || '–'}</span></td>
                          <td>{p.nationality || '–'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
            }
          </Card>

          {/* Managers */}
          <Card>
            <CardHeader>
              Managers <CountBadge n={managers.length} />
            </CardHeader>
            {!managers.length
              ? <EmptyState emoji="👔" title={`No managers for "${q}"`} />
              : <div style={{overflowX:'auto'}}>
                  <table className={s.table}>
                    <thead><tr><th></th><th>Manager</th><th>Current Club</th><th>Country</th></tr></thead>
                    <tbody>
                      {managers.map(m => (
                        <tr key={m.id} onClick={() => nav(`/manager/${m.id}`)} style={{cursor:'pointer'}}>
                          <td style={{width: 40}}><ProxyImage type="manager" id={m.id} fallback={<div className={s.initials} style={{background:'var(--bg-secondary)',fontSize:'1rem'}}>👔</div>} style={{width:24,height:24,borderRadius:'50%',objectFit:'cover'}} /></td>
                          <td className={s.nameCell}>
                            <Link to={`/manager/${m.id}`} onClick={e=>e.stopPropagation()}>{m.name}</Link>
                          </td>
                          <td>{m.current_team_name
                            ? <Link to={`/team/${m.current_team_id}`} onClick={e=>e.stopPropagation()} style={{color:'var(--accent)'}}>{m.current_team_name}</Link>
                            : '–'}
                          </td>
                          <td>{m.country || '–'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
            }
          </Card>

          {/* Venues / Stadiums */}
          <Card>
            <CardHeader>
              Stadiums <CountBadge n={venues.length} />
            </CardHeader>
            {!venues.length
              ? <EmptyState emoji="🏟" title={`No stadiums for "${q}"`} />
              : <div style={{overflowX:'auto'}}>
                  <table className={s.table}>
                    <thead><tr><th></th><th>Stadium</th><th>City</th><th>Country</th><th>Capacity</th></tr></thead>
                    <tbody>
                      {venues.map(v => (
                        <tr key={v.id} style={{cursor:'default'}}>
                          <td style={{width: 40}}><ProxyImage type="venue" id={v.id} fallback={<div className={s.initials} style={{fontSize:'1rem'}}>🏟</div>} style={{width:24,height:24,borderRadius:4,objectFit:'cover'}} /></td>
                          <td className={s.nameCell}>{v.name}</td>
                          <td>{v.city || '–'}</td>
                          <td>{v.country || '–'}</td>
                          <td>{v.capacity ? Number(v.capacity).toLocaleString() : '–'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
            }
          </Card>
        </>
      )}
    </div>
  )
}
