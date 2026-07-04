import { useState, useEffect } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { fetchManager, formatDate } from '../../api'
import { Spinner, EmptyState, Card, CardHeader, FormBadge, Tabs, ProxyImage } from '../../components/Shared'
import s from './Manager.module.css'

const TABS = [
  { id: 'career',  label: '📋 Career History' },
  { id: 'results', label: '📊 Recent Results' },
]

function ResultBadge({ result }) {
  const map = { W: s.bW, D: s.bD, L: s.bL }
  return <span className={`${s.resultBadge} ${map[result] || ''}`}>{result}</span>
}

export default function Manager() {
  const { id }  = useParams()
  const nav     = useNavigate()
  const [data, setData]       = useState(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab]         = useState('career')

  useEffect(() => {
    setLoading(true)
    fetchManager(id)
      .then(d  => { setData(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [id])

  const m      = data?.manager || {}
  const career = data?.career  || []
  const recent = data?.recent  || []
  const record = data?.record  || {}

  useEffect(() => {
    if (m.name) document.title = `${m.name} – FootballHub`
  }, [m.name])

  if (loading) return <div className={s.page}><Card><Spinner /></Card></div>
  if (!data)   return <div className={s.page}><Card><EmptyState emoji="⚠️" title="Manager not found" /></Card></div>

  const totalTrophies = career.reduce((acc, c) => acc + (c.trophies || 0), 0)

  return (
    <div className={s.page}>
      {/* ── Profile Header ─────────────────────────────── */}
      <div className={s.profileHeader}>
        <div className={s.profileAvatar}>
          <ProxyImage type="manager" id={m.id} alt={m.name} fallback="👔" style={{width: '100%', height: '100%', borderRadius: '50%', objectFit: 'cover'}} />
        </div>
        <div className={s.profileInfo}>
          <h1 className={s.profileName}>{m.name}</h1>
          <div className={s.profileMeta}>
            {m.country && <span>🌍 {m.country}</span>}
            {m.tactical_profile && <span className={s.tacticalBadge}>{m.tactical_profile}</span>}
            {m.preferred_formation && (
              <span className={s.formationBadge}>{m.preferred_formation}</span>
            )}
            {m.current_team_name && m.current_team_id && (
              <Link to={`/team/${m.current_team_id}`} className={s.teamLink}>
                🏟 {m.current_team_name}
              </Link>
            )}
          </div>
        </div>

        {/* Record stats */}
        <div className={s.recordGrid}>
          <div className={s.recordCell}>
            <div className={s.recordVal}>{record.total || (m.matches_total || 0)}</div>
            <div className={s.recordLbl}>Matches</div>
          </div>
          <div className={s.recordCell}>
            <div className={s.recordVal} style={{ color: 'var(--green)' }}>{record.wins || m.wins || 0}</div>
            <div className={s.recordLbl}>Wins</div>
          </div>
          <div className={s.recordCell}>
            <div className={s.recordVal}>{record.draws || m.draws || 0}</div>
            <div className={s.recordLbl}>Draws</div>
          </div>
          <div className={s.recordCell}>
            <div className={s.recordVal} style={{ color: 'var(--red)' }}>{record.losses || m.losses || 0}</div>
            <div className={s.recordLbl}>Losses</div>
          </div>
          <div className={s.recordCell}>
            <div className={s.recordVal} style={{ color: 'var(--green)' }}>
              {m.win_pct ? `${parseFloat(m.win_pct).toFixed(0)}%` : '–'}
            </div>
            <div className={s.recordLbl}>Win Rate</div>
          </div>
          {totalTrophies > 0 && (
            <div className={s.recordCell}>
              <div className={s.recordVal} style={{ color: 'var(--yellow)' }}>🏆 {totalTrophies}</div>
              <div className={s.recordLbl}>Trophies</div>
            </div>
          )}
        </div>
      </div>

      {/* ── Stats row ──────────────────────────────────── */}
      {(m.avg_goals_scored || m.avg_goals_conceded || m.avg_possession || m.over_25_pct) && (
        <div className={s.statsStrip}>
          {m.avg_goals_scored != null && (
            <div className={s.stripStat}>
              <span className={s.stripVal} style={{ color: 'var(--green)' }}>{parseFloat(m.avg_goals_scored).toFixed(2)}</span>
              <span className={s.stripLbl}>Avg Goals Scored</span>
            </div>
          )}
          {m.avg_goals_conceded != null && (
            <div className={s.stripStat}>
              <span className={s.stripVal} style={{ color: 'var(--red)' }}>{parseFloat(m.avg_goals_conceded).toFixed(2)}</span>
              <span className={s.stripLbl}>Avg Goals Conceded</span>
            </div>
          )}
          {m.avg_possession != null && (
            <div className={s.stripStat}>
              <span className={s.stripVal}>{parseFloat(m.avg_possession).toFixed(1)}%</span>
              <span className={s.stripLbl}>Avg Possession</span>
            </div>
          )}
          {m.over_25_pct != null && (
            <div className={s.stripStat}>
              <span className={s.stripVal}>{parseFloat(m.over_25_pct).toFixed(0)}%</span>
              <span className={s.stripLbl}>Over 2.5 Rate</span>
            </div>
          )}
          {m.btts_pct != null && (
            <div className={s.stripStat}>
              <span className={s.stripVal}>{parseFloat(m.btts_pct).toFixed(0)}%</span>
              <span className={s.stripLbl}>BTTS Rate</span>
            </div>
          )}
          {m.clean_sheet_pct != null && (
            <div className={s.stripStat}>
              <span className={s.stripVal}>{parseFloat(m.clean_sheet_pct).toFixed(0)}%</span>
              <span className={s.stripLbl}>Clean Sheet %</span>
            </div>
          )}
        </div>
      )}

      <Tabs tabs={TABS} active={tab} onSelect={setTab} />

      {/* ── Career History Tab ──────────────────────────── */}
      {tab === 'career' && (
        <Card>
          <CardHeader>Career Timeline</CardHeader>
          {!career.length
            ? <EmptyState emoji="📋" title="No career data yet" text="Career history will appear once harvested." />
            : (
              <div className={s.careerTimeline}>
                {career.map((stint, i) => (
                  <div key={i} className={s.careerItem}>
                    <div className={s.careerDot} />
                    <div className={s.careerContent}>
                      <div className={s.careerTeam}>{stint.team_name || 'Unknown Club'}</div>
                      <div className={s.careerDates}>
                        {stint.start_date ? formatDate(stint.start_date) : 'Unknown'}
                        {' – '}
                        {stint.end_date ? formatDate(stint.end_date) : <span className={s.currentTag}>Present</span>}
                      </div>
                      <div className={s.careerMeta}>
                        {stint.matches != null && (
                          <span className={s.careerStat}><strong>{stint.matches}</strong> matches</span>
                        )}
                        {stint.trophies > 0 && (
                          <span className={s.trophyStat}>🏆 <strong>{stint.trophies}</strong> trophies</span>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )
          }
        </Card>
      )}

      {/* ── Recent Results Tab ──────────────────────────── */}
      {tab === 'results' && (
        <Card>
          <CardHeader>Recent Match Results</CardHeader>
          {!recent.length
            ? <EmptyState emoji="📊" title="No results data yet" text="Match results will appear once harvested." />
            : (
              <div style={{ overflowX: 'auto' }}>
                <table className={s.resultsTable}>
                  <thead><tr>
                    <th>Date</th>
                    <th>Team</th>
                    <th>Opponent</th>
                    <th>Score</th>
                    <th>Result</th>
                  </tr></thead>
                  <tbody>
                    {recent.map((r, i) => (
                      <tr key={i} className={s.resultRow}
                        onClick={() => r.match_id && nav(`/match/${r.match_id}`)}
                        style={{ cursor: r.match_id ? 'pointer' : 'default' }}>
                        <td className={s.dateCell}>{r.event_date ? formatDate(r.event_date) : '–'}</td>
                        <td className={s.teamCell}>{r.team_name || '–'}</td>
                        <td className={s.opponentCell}>{r.opponent_name || '–'}</td>
                        <td className={s.scoreCell}>{r.score || '–'}</td>
                        <td><ResultBadge result={r.result} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          }
        </Card>
      )}
    </div>
  )
}
