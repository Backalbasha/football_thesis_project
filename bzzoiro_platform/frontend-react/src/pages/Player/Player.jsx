import { useState, useEffect } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { fetchPlayer, formatDate, safeFixed, formatPosition } from '../../api'
import { Spinner, EmptyState, Card, CardHeader, Tabs, Badge, ProxyImage } from '../../components/Shared'
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer, Tooltip } from 'recharts'
import s from './Player.module.css'

const TABS = [
  { id: 'performances', label: '🗓 Matches' },
  { id: 'career',       label: '📅 Career Stats' },
  { id: 'transfers',    label: '🔄 Transfers' },
  { id: 'national',     label: '🌍 International' },
]

function ageFromDOB(dob) {
  if (!dob) return null
  const diff = Date.now() - new Date(dob).getTime()
  return Math.floor(diff / (365.25 * 24 * 3600 * 1000))
}

function formatFee(fee) {
  if (!fee) return 'Undisclosed'
  const lower = fee.toLowerCase()
  if (lower === 'free' || lower === '0') return 'Free Transfer'
  if (lower === 'loan') return 'Loan'
  return fee
}

function TransferTypeBadge({ type }) {
  const map = {
    'permanent': { label: 'Permanent', cls: s.transferPermanent },
    'loan':      { label: 'Loan',      cls: s.transferLoan },
    'free':      { label: 'Free',      cls: s.transferFree },
    'end_of_contract': { label: 'Free', cls: s.transferFree },
  }
  const t = map[(type || '').toLowerCase()] || { label: type || 'Transfer', cls: s.transferPermanent }
  return <span className={`${s.transferTypeBadge} ${t.cls}`}>{t.label}</span>
}

export default function Player() {
  const { id }  = useParams()
  const nav     = useNavigate()
  const [data, setData]       = useState(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab]         = useState('performances')

  useEffect(() => {
    setLoading(true)
    fetchPlayer(id)
      .then(d  => { setData(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [id])

  const p            = data?.player       || {}
  const career       = data?.career       || {}
  const recent       = data?.recent       || []
  const careerStats  = data?.career_stats || []
  const transfers    = data?.transfers    || []
  const nationalTeam = data?.national_team || []

  useEffect(() => {
    if (p.name) document.title = `${p.name} – FootballHub`
  }, [p.name])

  if (loading) return <div className={s.page}><Card><Spinner /></Card></div>
  if (!data)   return <div className={s.page}><Card><EmptyState emoji="⚠️" title="Player not found" /></Card></div>

  const age = ageFromDOB(p.date_of_birth)
  const mv  = p.market_value_eur
    ? (p.market_value_eur >= 1_000_000
      ? `€${(p.market_value_eur / 1_000_000).toFixed(1)}M`
      : `€${(p.market_value_eur / 1_000).toFixed(0)}K`)
    : null

  const careerSummary = [
    { label: 'Goals',         val: career.goals   || 0,                          color: 'var(--green)' },
    { label: 'Assists',       val: career.assists  || 0,                         color: '' },
    { label: 'Avg Rating',    val: career.avg_rating || '–',                     color: 'var(--accent)' },
    { label: 'Total xG',      val: career.total_xg ? safeFixed(career.total_xg) : '0.00', color: '' },
    { label: 'Shots',         val: career.shots || 0,                            color: '' },
    { label: 'Tackles',       val: career.tackles || 0,                          color: '' },
    { label: 'Interceptions', val: career.interceptions || 0,                    color: '' },
  ]

  const statsBySeason = {}
  for (const row of careerStats) {
    if (!statsBySeason[row.season]) statsBySeason[row.season] = []
    statsBySeason[row.season].push(row)
  }

  return (
    <div className={s.page}>
      {/* ── Profile Header ───────────────────────────── */}
      <div className={s.profileHeader}>
        <div className={s.profileAvatar}>
          <ProxyImage type="player" id={p.id} alt={p.name} fallback={p.position ? <span className={s.avatarPos}>{p.position}</span> : '👤'} style={{width: 80, height: 80, borderRadius: '50%', objectFit: 'cover'}} />
        </div>
        <div className={s.profileInfo}>
          <h1 className={s.profileName}>{p.name}</h1>
          <div className={s.profileMeta}>
            {p.team_name && p.team_id && (
              <Link to={`/team/${p.team_id}`} className={s.metaLink}>
                👕 {p.team_name}{p.current_jersey_number ? ` (#${p.current_jersey_number})` : ''}
              </Link>
            )}
            {p.nationality && <span>🌍 {p.nationality}</span>}
            {p.position && (
              <span className={s.positionBadge}>{formatPosition(p.position)}</span>
            )}
            {age && <span>🎂 Age {age}</span>}
            {p.height_cm > 0 && <span>📏 {p.height_cm} cm</span>}
            {p.preferred_foot && p.preferred_foot !== 'Unknown' && (
              <span>👟 {p.preferred_foot} foot</span>
            )}
            {mv && <span className={s.marketValue}>💰 {mv}</span>}
          </div>
        </div>

        {/* Radar chart + attribute pills */}
        {(p.attr_attacking || p.attr_technical || p.attr_tactical || p.attr_defending || p.attr_creativity) ? (
          <div className={s.radarWrap}>
            <ResponsiveContainer width="100%" height={220}>
              <RadarChart data={[
                { subject: 'Attack',    value: p.attr_attacking  || 0 },
                { subject: 'Technical', value: p.attr_technical  || 0 },
                { subject: 'Tactical',  value: p.attr_tactical   || 0 },
                { subject: 'Defence',   value: p.attr_defending  || 0 },
                { subject: 'Creativity',value: p.attr_creativity || 0 },
              ]}>
                <PolarGrid stroke="hsl(224,16%,22%)" />
                <PolarAngleAxis dataKey="subject" tick={{ fill: 'hsl(224,20%,60%)', fontSize: 11 }} />
                <Radar dataKey="value" stroke="hsl(217,91%,60%)" fill="hsl(217,91%,60%)" fillOpacity={0.35}
                  strokeWidth={2} dot={{ r: 3, fill: 'hsl(217,91%,70%)' }} />
                <Tooltip
                  contentStyle={{ background: 'hsl(224,16%,12%)', border: '1px solid hsl(224,16%,20%)', borderRadius: 8, fontSize: '0.8rem' }}
                  itemStyle={{ color: 'hsl(217,91%,70%)' }}
                />
              </RadarChart>
            </ResponsiveContainer>
            <div className={s.attributes}>
              {[
                { key: 'ATT', val: p.attr_attacking,  color: 'var(--green)' },
                { key: 'TEC', val: p.attr_technical,  color: 'var(--accent)' },
                { key: 'TAC', val: p.attr_tactical,   color: 'var(--purple)' },
                { key: 'DEF', val: p.attr_defending,  color: 'var(--orange)' },
                { key: 'CRE', val: p.attr_creativity, color: 'var(--yellow)' },
              ].filter(a => a.val).map(a => (
                <div key={a.key} className={s.attrPill}>
                  <div className={s.attrBar}
                    style={{ '--fill': `${Math.min(a.val / 100 * 100, 100)}%`, '--col': a.color }} />
                  <span className={s.attrKey}>{a.key}</span>
                  <span className={s.attrVal} style={{ color: a.color }}>{a.val}</span>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className={s.noRatingPlaceholder}>
            <span style={{fontSize:'0.75rem', color:'var(--text-muted)', fontStyle:'italic'}}>
              No attribute ratings available for this player
            </span>
          </div>
        )}
      </div>

      <div className={s.body}>
        {/* ── Sidebar – Career Totals ──────────────────── */}
        <aside className={s.sidebar}>
          <Card>
            <CardHeader>Performance Stats</CardHeader>
            <div style={{fontSize:'0.68rem', color:'var(--text-muted)', padding:'4px 14px 8px', fontStyle:'italic'}}>
              From harvested DB matches only
            </div>
            <div>
              {careerSummary.map(cs => (
                <div key={cs.label} className={s.careerRow}>
                  <span className={s.careerLabel}>{cs.label}</span>
                  <span className={s.careerVal} style={cs.color ? { color: cs.color } : {}}>{cs.val}</span>
                </div>
              ))}
            </div>
          </Card>

          {nationalTeam.length > 0 && (
            <Card>
              <CardHeader>🌍 International</CardHeader>
              {nationalTeam.map(nt => (
                <div key={nt.id} className={s.ntCard}>
                  <div className={s.ntName}>{nt.national_team_name}</div>
                  <div className={s.ntStats}>
                    <span><strong>{nt.caps || 0}</strong> <small>caps</small></span>
                    <span><strong style={{ color: 'var(--green)' }}>{nt.goals || 0}</strong> <small>goals</small></span>
                    {(nt.last_appearance_date || nt.debut_date) && (
                      <span className={s.ntDebut}>Last App: {formatDate(nt.last_appearance_date || nt.debut_date)}</span>
                    )}
                  </div>
                </div>
              ))}
            </Card>
          )}
        </aside>

        {/* ── Main content with tabs ───────────────────── */}
        <main>
          <Tabs 
            tabs={TABS.map(t => {
              let disabled = false
              if (t.id === 'career' && !careerStats.length) disabled = true
              if (t.id === 'transfers' && !transfers.length) disabled = true
              if (t.id === 'national' && !nationalTeam.length) disabled = true
              return { ...t, disabled }
            })} 
            active={tab} 
            onSelect={setTab} 
          />

          {/* Tab: Recent Matches */}
          {tab === 'performances' && (
            <Card>
              <CardHeader>Recent Matches</CardHeader>
              {!recent.length ? (
                <EmptyState emoji="📊" title="No performance data yet" />
              ) : (
                <div style={{ overflowX: 'auto' }}>
                  <table className={s.perfTable}>
                    <thead><tr>
                      <th>Date</th>
                      <th>Match</th>
                      <th>Rtg</th>
                      <th>Min</th>
                      <th>G</th>
                      <th>A</th>
                      <th>Shots</th>
                      <th>xG</th>
                      <th>Tkl</th>
                    </tr></thead>
                    <tbody>
                      {recent.map(m => {
                        const rc  = m.rating >= 7.5 ? 'var(--green)' : m.rating >= 6.5 ? 'var(--text-primary)' : 'var(--red)'
                        const score = `${m.home_score ?? '–'}-${m.away_score ?? '–'}`
                        return (
                          <tr key={m.match_id || m.id} onClick={() => nav(`/match/${m.match_id || m.id}`)} style={{ cursor: 'pointer' }}>
                            <td className={s.dateCell}>{formatDate(m.event_date)}</td>
                            <td className={s.matchCell}>
                              <Link to={`/team/${m.home_team_id || ''}`} onClick={e => e.stopPropagation()} className={s.teamLink}>{m.home_team}</Link>
                              <span className={s.score}>{score}</span>
                              <Link to={`/team/${m.away_team_id || ''}`} onClick={e => e.stopPropagation()} className={s.teamLink}>{m.away_team}</Link>
                            </td>
                            <td style={{ color: rc, fontWeight: 800 }}>{m.rating ? parseFloat(m.rating).toFixed(1) : '–'}</td>
                            <td>{m.minutes_played || 0}</td>
                            <td>{m.goals || 0}</td>
                            <td>{m.assists || 0}</td>
                            <td>{m.total_shots || 0}</td>
                            <td>{m.expected_goals ? parseFloat(m.expected_goals).toFixed(2) : '–'}</td>
                            <td>{m.tackles || 0}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}

          {/* Tab: Season-by-Season Career Stats */}
          {tab === 'career' && (
            <Card>
              <CardHeader>Season-by-Season Career Stats</CardHeader>
              {!careerStats.length ? (
                <EmptyState emoji="📅" title="No career stats data yet" text="Career statistics will appear here once harvested." />
              ) : (
                <div style={{ overflowX: 'auto' }}>
                  <table className={s.perfTable}>
                    <thead><tr>
                      <th>Season</th>
                      <th>Club</th>
                      <th>Competition</th>
                      <th>Apps</th>
                      <th>Goals</th>
                      <th>Assists</th>
                      <th>YC</th>
                      <th>RC</th>
                    </tr></thead>
                    <tbody>
                      {careerStats.map((cs, i) => (
                        <tr key={i}>
                          <td className={s.seasonCell}>{cs.season ? `${cs.season}/${parseInt(cs.season)+1}` : '—'}</td>
                          <td style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                            {cs.team_id
                              ? <Link to={`/team/${cs.team_id}`} className={s.teamLink}>{cs.team_name || '–'}</Link>
                              : (cs.team_name || '–')
                            }
                          </td>
                          <td>{cs.competition_name || '–'}</td>
                          <td>{cs.matches || 0}</td>
                          <td style={{ color: 'var(--green)', fontWeight: 700 }}>{cs.goals || 0}</td>
                          <td>{cs.assists || 0}</td>
                          <td style={{ color: 'var(--yellow)' }}>{cs.yellow_cards || 0}</td>
                          <td style={{ color: 'var(--red)' }}>{cs.red_cards || 0}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}

          {/* Tab: Transfer History */}
          {tab === 'transfers' && (
            <Card>
              <CardHeader>Transfer History</CardHeader>
              {!transfers.length ? (
                <EmptyState emoji="🔄" title="No transfer data yet" text="Transfer history will appear here once harvested." />
              ) : (
                <div className={s.transferTimeline}>
                  {transfers.map((tr, i) => (
                    <div key={i} className={s.transferItem}>
                      <div className={s.transferDate}>
                        {tr.transfer_date ? formatDate(tr.transfer_date) : 'Unknown date'}
                      </div>
                      <div className={s.transferFlow}>
                        <div className={s.transferClub}>
                          {tr.from_team_id
                            ? <Link to={`/team/${tr.from_team_id}`} className={s.teamLink}>{tr.from_team_name || 'Unknown'}</Link>
                            : <span className={s.unknownClub}>{tr.from_team_name || 'Unknown'}</span>
                          }
                        </div>
                        <div className={s.transferArrow}>→</div>
                        <div className={`${s.transferClub} ${s.transferClubTo}`}>
                          {tr.to_team_id
                            ? <Link to={`/team/${tr.to_team_id}`} className={s.teamLink}>{tr.to_team_name || 'Unknown'}</Link>
                            : <span className={s.unknownClub}>{tr.to_team_name || 'Unknown'}</span>
                          }
                        </div>
                      </div>
                      <div className={s.transferMeta}>
                        <TransferTypeBadge type={tr.type} />
                        <span className={s.transferFeeLabel}>{formatFee(tr.fee)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          {/* Tab: International */}
          {tab === 'national' && (
            <Card>
              <CardHeader>International Career</CardHeader>
              {!nationalTeam.length ? (
                <EmptyState emoji="🌍" title="No international data yet" text="International appearances will appear here once harvested." />
              ) : (
                <div className={s.nationalList}>
                  {nationalTeam.map(nt => (
                    <div key={nt.id} className={s.nationalCard}>
                      <div className={s.nationalFlag}>🏳️</div>
                      <div className={s.nationalInfo}>
                        <div className={s.nationalName}>{nt.national_team_name}</div>
                        {(nt.last_appearance_date || nt.debut_date) && (
                          <div className={s.nationalDebut}>
                            Last App: {formatDate(nt.last_appearance_date || nt.debut_date)}
                          </div>
                        )}
                        {nt.debut_date && (
                          <div className={s.nationalDebut} style={{opacity:0.6}}>
                            Debut: {formatDate(nt.debut_date)}
                          </div>
                        )}
                      </div>
                      <div className={s.nationalStats}>
                        <div className={s.nationalStat}>
                          <span className={s.nationalStatVal}>{nt.caps || 0}</span>
                          <span className={s.nationalStatLbl}>Caps</span>
                        </div>
                        <div className={s.nationalStat}>
                          <span className={s.nationalStatVal} style={{ color: 'var(--green)' }}>{nt.goals || 0}</span>
                          <span className={s.nationalStatLbl}>Goals</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}
        </main>
      </div>
    </div>
  )
}
