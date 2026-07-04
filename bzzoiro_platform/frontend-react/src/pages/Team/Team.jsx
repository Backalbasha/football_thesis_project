import { useState, useEffect } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { fetchTeam, formatDate, formatDateTime, teamInitials, formatPosition } from '../../api'
import MatchRow from '../../components/MatchRow/MatchRow'
import { Spinner, EmptyState, Card, CardHeader, Badge, FormBadge, ProxyImage, Tabs } from '../../components/Shared'
import s from './Team.module.css'

const TABS = [
  { id: 'matches',  label: '✅ Results'  },
  { id: 'squad',    label: '👕 Squad'    },
  { id: 'fixtures', label: '🗓 Fixtures' },
]

const POSITION_GROUPS = [
  { key: 'G', label: 'Goalkeepers' },
  { key: 'D', label: 'Defenders'   },
  { key: 'M', label: 'Midfielders' },
  { key: 'F', label: 'Forwards'    },
]

function formatMarketValue(v) {
  if (!v || v <= 0) return null
  if (v >= 1_000_000) return `€${(v / 1_000_000).toFixed(1)}M`
  return `€${(v / 1_000).toFixed(0)}K`
}

function calcAge(dob) {
  if (!dob) return null
  return Math.floor((Date.now() - new Date(dob)) / (365.25 * 24 * 3600 * 1000))
}

export default function Team() {
  const { id }  = useParams()
  const nav     = useNavigate()
  const [data, setData]       = useState(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab]         = useState('matches')
  const [seasonId, setSeasonId] = useState('')

  useEffect(() => {
    setLoading(true)
    fetchTeam(id, seasonId || null)
      .then(d  => { setData(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [id, seasonId])

  const t = data?.team || {}
  useEffect(() => {
    if (t.name) document.title = `${t.name} – FootballHub`
  }, [t.name])

  if (loading) return <div className={s.page}><Card><Spinner /></Card></div>
  if (!data)   return <div className={s.page}><Card><EmptyState emoji="⚠️" title="Team not found" /></Card></div>

  const stats    = data.stats    || {}
  const scorers  = data.scorers  || []
  const recent   = data.recent   || []
  const form     = data.form     || []
  const squad    = data.squad    || []
  const fixtures = data.fixtures || []
  const coach    = data.coach    || null
  const gd       = (stats.goals_for || 0) - (stats.goals_against || 0)

  const recentFormWithMatches = [...recent].slice(0, 5).reverse().map(m => {
    const isHome = m.home_team_id === parseInt(id)
    const hs = m.home_score ?? '–'
    const as = m.away_score ?? '–'
    let result = 'D'
    if (hs !== '–' && as !== '–') {
      if (isHome) result = hs > as ? 'W' : hs < as ? 'L' : 'D'
      else        result = as > hs ? 'W' : as < hs ? 'L' : 'D'
    }
    return { result, match: m }
  })

  return (
    <div className={s.page}>
      {/* ── Profile Header ──────────────────────────── */}
      <div className={s.profileHeader}>
        <div className={s.profileAvatar}>
          <ProxyImage type="team" id={t.id} alt={t.name} fallback={teamInitials(t.name)} style={{width:'100%',height:'100%',objectFit:'contain',padding:10}} />
        </div>
        <div className={s.profileInfo}>
          <h1 className={s.profileName}>{t.name}</h1>
          <div className={s.profileMeta}>
            {t.country    && <span>🌍 {t.country}</span>}
            {t.short_name && <span>🏷 {t.short_name}</span>}
            {t.foundation_year > 0 && <span>📅 Founded {t.foundation_year}</span>}
            {coach && (
              <Link to={`/manager/${coach.id}`} className={s.coachLink}>
                <ProxyImage type="manager" id={coach.id} fallback="👔" style={{width:24,height:24,borderRadius:'50%',objectFit:'cover'}} /> {coach.name}
                {coach.preferred_formation && <span className={s.formationTag}>{coach.preferred_formation}</span>}
                {coach.win_pct && <span className={s.winPct}>{parseFloat(coach.win_pct).toFixed(0)}% W</span>}
              </Link>
            )}
          </div>
        </div>
      </div>

      <div className={s.body}>
        {/* ── Sidebar ─────────────────────────────────── */}
        <aside className={s.sidebar}>
          {form.length > 0 && (
            <Card>
              <CardHeader>Recent Form</CardHeader>
              <div className={s.formRow}>
                {recentFormWithMatches.map((f, i) => <FormBadge key={i} result={f.result} match={f.match} />)}
              </div>
            </Card>
          )}

          {stats.played >= 0 && (
            <Card>
              <CardHeader>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>Season Stats</span>
                  {data.available_seasons && data.available_seasons.length > 0 && (
                    <select
                      value={seasonId}
                      onChange={e => setSeasonId(e.target.value)}
                      className={s.seasonSelect}
                    >
                      <option value="">All Competitions</option>
                      {data.available_seasons.map(st => (
                        <option key={st.season_id} value={st.season_id}>
                          {st.year ? `${st.year}/${parseInt(st.year)+1}` : ''} {st.league_name}
                        </option>
                      ))}
                    </select>
                  )}
                </div>
              </CardHeader>
              <div className={s.statsGrid}>
                <div className={s.statCell}><div className={s.statVal}>{stats.played}</div><div className={s.statLbl}>Played</div></div>
                <div className={s.statCell}><div className={s.statVal} style={{ color: 'var(--green)' }}>{stats.won}</div><div className={s.statLbl}>Won</div></div>
                <div className={s.statCell}><div className={s.statVal}>{stats.drawn}</div><div className={s.statLbl}>Drawn</div></div>
                <div className={s.statCell}><div className={s.statVal} style={{ color: 'var(--red)' }}>{stats.lost}</div><div className={s.statLbl}>Lost</div></div>
                <div className={s.statCell}><div className={s.statVal} style={{ color: 'var(--green)' }}>{stats.goals_for}</div><div className={s.statLbl}>GF</div></div>
                <div className={s.statCell}><div className={s.statVal} style={{ color: 'var(--red)' }}>{stats.goals_against}</div><div className={s.statLbl}>GA</div></div>
                <div className={`${s.statCell} ${s.statFull}`}>
                  <div className={s.statVal} style={{ color: gd >= 0 ? 'var(--green)' : 'var(--red)' }}>
                    {gd >= 0 ? '+' : ''}{gd}
                  </div>
                  <div className={s.statLbl}>Goal Diff</div>
                </div>
              </div>
            </Card>
          )}

          {scorers.length > 0 && (
            <Card>
              <CardHeader>Top Scorers</CardHeader>
              <table className={s.scorersTable}>
                <thead><tr><th>Player</th><th>G</th><th>A</th><th>Avg</th></tr></thead>
                <tbody>
                  {scorers.map((p, i) => (
                    <tr key={p.player_id} onClick={() => nav(`/player/${p.player_id}`)} style={{ cursor: 'pointer' }}>
                      <td>
                        <span className={s.scorerRank}>{i + 1}</span>
                        <Link to={`/player/${p.player_id}`} onClick={e => e.stopPropagation()} className={s.scorerName}>
                          {p.player_name}
                        </Link>
                      </td>
                      <td style={{ color: 'var(--green)', fontWeight: 800 }}>{p.total_goals}</td>
                      <td>{p.total_assists || 0}</td>
                      <td style={{ color: 'var(--accent)' }}>{p.avg_rating || '–'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </aside>

        {/* ── Main Content ─────────────────────────────── */}
        <main>
          <Tabs tabs={TABS} active={tab} onSelect={setTab} />

          {/* Tab: Recent Matches */}
          {tab === 'matches' && (
            <Card>
              <CardHeader>Recent Matches</CardHeader>
              {!recent.length
                ? <EmptyState emoji="📅" title="No matches found" />
                : recent.map(m => {
                    const isHome = m.home_team_id === parseInt(id)
                    const hs = m.home_score ?? '–'
                    const as = m.away_score ?? '–'
                    let result = 'D'
                    if (hs !== '–' && as !== '–') {
                      if (isHome) result = hs > as ? 'W' : hs < as ? 'L' : 'D'
                      else        result = as > hs ? 'W' : as < hs ? 'L' : 'D'
                    }
                    return (
                      <div key={m.id} style={{ display: 'flex', alignItems: 'center' }}>
                        <div style={{ flex: 1 }}><MatchRow match={m} focusTeamId={parseInt(id)} /></div>
                        <div style={{ padding: '0 12px', flexShrink: 0 }}><FormBadge result={result} match={m} /></div>
                      </div>
                    )
                  })
              }
            </Card>
          )}

          {/* Tab: Squad */}
          {tab === 'squad' && (
            <Card>
              <CardHeader>Current Squad {squad.length > 0 && <span style={{ color: 'var(--text-muted)', fontWeight: 400, fontSize: '0.8rem' }}>({squad.length} players)</span>}</CardHeader>
              {!squad.length
                ? <EmptyState emoji="👕" title="No squad data yet" text="Player data will appear once harvested." />
                : POSITION_GROUPS.map(grp => {
                    const grpPlayers = squad.filter(p => (p.position || '').toUpperCase() === grp.key)
                    if (!grpPlayers.length) return null
                    return (
                      <div key={grp.key}>
                        <div className={s.posGroupHeader}>{grp.label}</div>
                        <table className={s.squadTable}>
                          <thead><tr>
                            <th>#</th>
                            <th>Player</th>
                            <th>Pos</th>
                            <th>Nat</th>
                            <th>Age</th>
                            <th>Value</th>
                            <th>Foot</th>
                          </tr></thead>
                          <tbody>
                            {grpPlayers.map(p => (
                              <tr key={p.id} onClick={() => nav(`/player/${p.id}`)} style={{ cursor: 'pointer' }}>
                                <td className={s.jerseyCell}>{p.current_jersey_number || '–'}</td>
                                <td>
                                  <Link to={`/player/${p.id}`} onClick={e => e.stopPropagation()} className={s.playerNameLink}>
                                    {p.name}
                                  </Link>
                                </td>
                                <td><span className={s.posBadge} data-pos={(p.position||'').toUpperCase()}>{p.specific_position || formatPosition(p.position) || '–'}</span></td>
                                <td className={s.natCell}>{p.nationality || '–'}</td>
                                <td>{calcAge(p.date_of_birth) || '–'}</td>
                                <td className={s.valueCell}>{formatMarketValue(p.market_value_eur) || '–'}</td>
                                <td>{p.preferred_foot && p.preferred_foot !== 'Unknown' ? p.preferred_foot : '–'}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )
                  })
              }
            </Card>
          )}

          {/* Tab: Fixtures */}
          {tab === 'fixtures' && (
            <Card>
              <CardHeader>Upcoming Fixtures</CardHeader>
              {!fixtures.length
                ? <EmptyState emoji="🗓" title="No upcoming fixtures found" text="Fixture data will appear once harvested." />
                : (
                  <div className={s.fixtureList}>
                    {fixtures.map((fx, i) => {
                      const safeDate = (ds) => new Date(ds && !ds.endsWith('Z') ? ds + 'Z' : ds || 0)
                      return (
                      <div key={i} className={s.fixtureItem}>
                        <div className={s.fixtureDate}>
                          <div className={s.fixtureDateDay}>
                            {safeDate(fx.event_date).toLocaleDateString('en-GB', { weekday: 'short' })}
                          </div>
                          <div className={s.fixtureDateNum}>
                            {safeDate(fx.event_date).toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })}
                          </div>
                          <div className={s.fixtureTime}>
                            {safeDate(fx.event_date).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}
                          </div>
                        </div>
                        <div className={s.fixtureInfo}>
                          <div className={s.fixtureComp}>{fx.competition_name || 'Unknown Competition'}</div>
                          <div className={s.fixtureMatchup}>
                            {fx.is_home ? (
                              <>
                                <span className={s.fixtureTeamSelf}>{t.name}</span>
                                <span className={s.fixtureVs}>vs</span>
                                {fx.opponent_id
                                  ? <Link to={`/team/${fx.opponent_id}`} className={s.fixtureTeamLink}>{fx.opponent_name}</Link>
                                  : <span className={s.fixtureTeamLink}>{fx.opponent_name}</span>
                                }
                              </>
                            ) : (
                              <>
                                {fx.opponent_id
                                  ? <Link to={`/team/${fx.opponent_id}`} className={s.fixtureTeamLink}>{fx.opponent_name}</Link>
                                  : <span className={s.fixtureTeamLink}>{fx.opponent_name}</span>
                                }
                                <span className={s.fixtureVs}>vs</span>
                                <span className={s.fixtureTeamSelf}>{t.name}</span>
                              </>
                            )}
                          </div>
                        </div>
                        <div className={s.fixtureHomeBadge}>
                          {fx.is_home
                            ? <span className={s.homeBadge}>HOME</span>
                            : <span className={s.awayBadge}>AWAY</span>
                          }
                        </div>
                      </div>
                      )
                    })}

                  </div>
                )
              }
            </Card>
          )}
        </main>
      </div>
    </div>
  )
}
