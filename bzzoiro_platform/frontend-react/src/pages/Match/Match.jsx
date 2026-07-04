import { useState, useEffect } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { fetchMatch, fetchShots, fetchH2H, fetchOddsClosing, formatDateTime, safeFixed, teamInitials, impliedProb } from '../../api'
import { Spinner, EmptyState, Card, CardHeader, Tabs, Badge, ProxyImage } from '../../components/Shared'
import ShotmapCanvas from './ShotmapCanvas'
import PitchLineup from '../../components/PitchLineup/PitchLineup'
import ScorelineHeatmap from '../../components/ScorelineHeatmap/ScorelineHeatmap'
import s from './Match.module.css'

const TABS = [
  { id: 'summary',  label: '📊 Summary' },
  { id: 'timeline', label: '⏱ Timeline' },
  { id: 'momentum', label: '🌊 Momentum' },
  { id: 'stats',    label: '📈 Stats' },
  { id: 'shotmap',  label: '🎯 Shotmap' },
  { id: 'lineups',  label: '👕 Lineups' },
  { id: 'players',  label: '👤 Players' },
  { id: 'h2h',      label: '🆚 H2H' },
  { id: 'odds',     label: '💰 Odds' },
]

export default function Match() {
  const { id } = useParams()
  const [data, setData]     = useState(null)
  const [shots, setShots]   = useState(null)
  const [momentum, setMomentum] = useState(null)
  const [h2h, setH2h]       = useState(null)
  const [tab, setTab]       = useState('summary')
  const [loading, setLoading] = useState(true)
  const [error, setError]   = useState(null)

  useEffect(() => {
    setLoading(true)
    fetchMatch(id)
      .then(d => { setData(d); setLoading(false) })
      .catch(() => { setError('Match not found'); setLoading(false) })
  }, [id])

  useEffect(() => {
    if (!data?.match || data.match.status !== 'inprogress') return
    const t = setInterval(() => fetchMatch(id).then(setData).catch(() => {}), 30000)
    return () => clearInterval(t)
  }, [id, data?.match?.status])

  useEffect(() => {
    if (tab === 'shotmap' && shots === null) {
      fetchShots(id).then(d => setShots(d.shots || [])).catch(() => setShots([]))
    }
  }, [tab, id]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (tab === 'momentum' && momentum === null) {
      import('../../api').then(({ fetchMomentum }) => {
        fetchMomentum(id).then(d => setMomentum(d.momentum || [])).catch(() => setMomentum([]))
      })
    }
  }, [tab, id]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (tab !== 'h2h' || h2h !== null || !data?.match) return
    const { home_team_id, away_team_id } = data.match
    if (home_team_id && away_team_id) {
      fetchH2H(home_team_id, away_team_id)
        .then(d => setH2h(d))
        .catch(() => setH2h({}))
    }
  }, [tab, data?.match?.home_team_id, data?.match?.away_team_id]) // eslint-disable-line react-hooks/exhaustive-deps

  if (loading) return <div style={{maxWidth:1100,margin:'0 auto',padding:20}}><Card><Spinner /></Card></div>
  if (error)   return <div style={{maxWidth:1100,margin:'0 auto',padding:20}}><Card><EmptyState emoji="⚠️" title="Match not found" text={<Link to="/">← Go home</Link>} /></Card></div>

  const m = data.match || {}

  return (
    <div className={s.page}>
      <MatchHeader m={m} onTabSelect={setTab} />
      <Tabs tabs={TABS} active={tab} onSelect={setTab} />

      {tab === 'summary'  && <SummaryTab  data={data} m={m} />}
      {tab === 'timeline' && <TimelineTab data={data} m={m} />}
      {tab === 'momentum' && <MomentumTab momentum={momentum} m={m} events={data?.events || []} />}
      {tab === 'stats'    && <StatsTab    data={data} m={m} />}
      {tab === 'shotmap'  && <ShotmapTab  shots={shots} m={m} />}
      {tab === 'lineups'  && <LineupsTab  data={data} m={m} />}
      {tab === 'players'  && <PlayersTab  data={data} m={m} />}
      {tab === 'h2h'      && <H2HTab      h2h={h2h} m={m} />}
      {tab === 'odds'     && <OddsTab     m={m} data={data} />}
    </div>
  )
}

function MomentumTab({ momentum, m, events }) {
  const [MomentumChart, setMomentumChart] = useState(null);

  useEffect(() => {
    import('./MomentumChart').then(mod => setMomentumChart(() => mod.default));
  }, []);

  if (!MomentumChart) return <div style={{padding: 20}}><Spinner /></div>;

  return (
    <MomentumChart 
      momentumData={momentum} 
      homeTeamName={m.home_team || 'Home'} 
      awayTeamName={m.away_team || 'Away'} 
      events={events}
    />
  );
}

function MatchHeader({ m, onTabSelect }) {
  const hasPen = m.home_score_pen != null && m.away_score_pen != null;
  const hasEt = m.home_score_et != null && m.away_score_et != null;
  const isAetOrPen = m.period === 'AET' || m.period === 'PEN' || hasPen || hasEt;
  
  const ftHs = parseInt(m.home_score || 0, 10);
  const ftAs = parseInt(m.away_score || 0, 10);
  const etHs = parseInt(m.home_score_et || 0, 10);
  const etAs = parseInt(m.away_score_et || 0, 10);

  let hsFull = ftHs;
  let asFull = ftAs;
  if (isAetOrPen) {
    hsFull = ftHs + (isNaN(etHs) ? 0 : etHs);
    asFull = ftAs + (isNaN(etAs) ? 0 : etAs);
  } else {
    hsFull = m.home_score ?? '–';
    asFull = m.away_score ?? '–';
  }

  const isLive = m.status === 'inprogress'
  const ht = m.home_team || `Team ${m.home_team_id}`
  const at = m.away_team || `Team ${m.away_team_id}`

  useEffect(() => { document.title = `${ht} vs ${at} – FootballHub` }, [ht, at])

  return (
    <div className={s.header}>
      {m.league && (
        <div className={s.headerMeta}>
          <ProxyImage type="league" id={m.league_id} alt={m.league} fallback="🏆" style={{height: 18, width: 18, verticalAlign: 'text-bottom', marginRight: 6}} />
          <Link to={`/league/${m.league_id || ''}`} className={s.leagueLink}>{m.league}</Link>
          {m.season ? ` · ${m.season}` : ''}
          {m.round_number ? ` · Matchday ${m.round_number}` : ''}
        </div>
      )}
      <div className={s.headerTeams}>
        <Link to={`/team/${m.home_team_id}`} className={s.headerTeam}>
          <div className={s.headerLogo}>
            <ProxyImage type="team" id={m.home_team_id} alt={ht} fallback={teamInitials(ht)} style={{width: '100%', height: '100%', objectFit: 'contain', padding: '4px'}} />
          </div>
          <div className={s.headerTeamName}>{ht}</div>
        </Link>
        <div className={s.headerScoreWrap}>
          {(m.period === 'PEN' || hasPen) && (
            <div style={{color:'var(--accent)', fontWeight:'900', fontSize:'0.85rem', marginBottom:'4px', background:'rgba(59, 130, 246, 0.15)', padding:'2px 8px', borderRadius:'12px', display:'inline-block'}}>PENALTIES</div>
          )}
          {(m.period === 'AET' || (hasEt && !hasPen)) && (
            <div style={{color:'var(--text-muted)', fontWeight:'bold', fontSize:'0.85rem', marginBottom:'4px'}}>AFTER EXTRA TIME</div>
          )}
          <div className={s.headerScore} style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {hsFull} 
            {hasPen && <span style={{fontSize:'0.65em', color:'var(--text-muted)', margin:'0 8px'}}>({m.home_score_pen})</span>}
            <span style={{ margin: '0 8px' }}>:</span>
            {hasPen && <span style={{fontSize:'0.65em', color:'var(--text-muted)', margin:'0 8px'}}>({m.away_score_pen})</span>}
            {asFull}
          </div>
          {hasPen && (
            <div className={s.htScore}>PEN: {m.home_score_pen} – {m.away_score_pen}</div>
          )}
          {isAetOrPen && m.home_score_et != null && (
            <div className={s.htScore}>AET: {m.home_score_et} – {m.away_score_et}</div>
          )}
          {isAetOrPen && (
            <div className={s.htScore}>FT: {m.home_score} – {m.away_score}</div>
          )}
          {(m.home_score_ht != null) && (
            <div className={s.htScore}>HT: {m.home_score_ht} – {m.away_score_ht}</div>
          )}
          <div style={{marginTop:6}}>
            {isLive
              ? <span className={s.liveBadge}><span className={s.liveDot} />LIVE</span>
              : <span className={s.statusBadge}>{String(m.status || 'finished').charAt(0).toUpperCase() + String(m.status || 'finished').slice(1).toLowerCase()}</span>}
          </div>
        </div>
        <Link to={`/team/${m.away_team_id}`} className={s.headerTeam}>
          <div className={s.headerLogo}>
            <ProxyImage type="team" id={m.away_team_id} alt={at} fallback={teamInitials(at)} style={{width: '100%', height: '100%', objectFit: 'contain', padding: '4px'}} />
          </div>
          <div className={s.headerTeamName}>{at}</div>
        </Link>
      </div>
      <div className={s.headerInfo}>
        {m.event_date && <span>📅 {formatDateTime(m.event_date)}</span>}
        {m.venue_name && <span>🏟 {m.venue_name}</span>}
        {m.referee_name && <span>👨‍⚖️ {m.referee_name}</span>}
        {m.attendance && <span>👥 {Number(m.attendance).toLocaleString()}</span>}
        {m.is_local_derby && <span>🔥 Derby</span>}
      </div>
    </div>
  )
}

function SummaryTab({ data, m }) {
  const goals = (data.events || []).filter(e => ['GOAL','goal','PENALTY'].includes(e.type))
  const pred  = m.prob_home ? m : null
  const ht = m.home_team || 'Home'
  const at = m.away_team || 'Away'

  return (
    <>
      {pred && (
        <Card>
          <CardHeader>AI Prediction</CardHeader>
          <div className={s.predRow}>
            <div className={s.predCell}><div className={s.predVal} style={{color:'var(--green)'}}>{pred.prob_home ?? '–'}%</div><div className={s.predLabel}>Home</div></div>
            <div className={s.predCell}><div className={s.predVal}>{pred.prob_draw ?? '–'}%</div><div className={s.predLabel}>Draw</div></div>
            <div className={s.predCell}><div className={s.predVal} style={{color:'var(--orange)'}}>{pred.prob_away ?? '–'}%</div><div className={s.predLabel}>Away</div></div>
            {pred.most_likely_score && <div className={s.predCell}><div className={s.predVal} style={{color:'var(--accent)'}}>{pred.most_likely_score}</div><div className={s.predLabel}>Predicted</div></div>}
          </div>
        </Card>
      )}
      <Card>
        <CardHeader>
          Goals <Badge>{goals.length}</Badge>
        </CardHeader>
        <div className={s.goalHeader}><span>{ht}</span><span>{at}</span></div>
        {!goals.length && <EmptyState emoji="⚽" title="No goals" />}
        {goals.map((g, i) => {
          const min = `${g.minute}'${g.added_time > 0 ? `+${g.added_time}` : ''}`
          return (
            <div key={i} className={`${s.goalRow} ${g.is_home ? '' : s.goalRowAway}`}>
              {g.is_home ? (
                <>
                  <span>⚽ {g.player_id ? <Link to={`/player/${g.player_id}`}>{g.player_name || 'Goal'}</Link> : (g.player_name || 'Goal')} {g.assist_name && <span style={{fontSize: '0.85em', color: 'var(--text-muted)'}}>({g.assist_name})</span>}</span>
                  <span className={s.goalMin}>{min}</span>
                  <span />
                </>
              ) : (
                <>
                  <span />
                  <span className={s.goalMin}>{min}</span>
                  <span style={{textAlign:'right'}}>⚽ {g.player_id ? <Link to={`/player/${g.player_id}`}>{g.player_name || 'Goal'}</Link> : (g.player_name || 'Goal')} {g.assist_name && <span style={{fontSize: '0.85em', color: 'var(--text-muted)'}}>({g.assist_name})</span>}</span>
                </>
              )}
            </div>
          )
        })}
      </Card>
    </>
  )
}

function TimelineTab({ data, m }) {
  const events = data.events || []
  const iconMap = {
    GOAL:'⚽', YELLOW_CARD:'🟨', RED_CARD:'🟥', CARD:'🟨',
    SUBSTITUTION:'🔄', VAR:'📺', SHOT:'👟', BIG_CHANCE:'💥',
    PERIOD:'⏱', PENALTY:'🎯', INJURY_TIME:'⏰'
  }
  if (!events.length) return <Card><EmptyState emoji="⏱" title="No timeline data" /></Card>

  return (
    <Card>
      <CardHeader>
        Match Timeline
        <span style={{display:'flex',gap:18,fontSize:'0.72rem',color:'var(--text-secondary)',fontWeight:400,textTransform:'none'}}>
          <span>{m.home_team}</span><span style={{color:'var(--text-muted)'}}>·</span><span>{m.away_team}</span>
        </span>
      </CardHeader>
      
      {/* Visual Timeline Bar */}
      <EventsTimelineBar events={events} />

      {events.map((e, i) => {
        const isAway = !e.is_home
        const min = `${e.minute || 0}'${e.added_time > 0 ? `+${e.added_time}` : ''}`
        let icon = iconMap[e.type] || '•'
        if (e.type === 'CARD') {
          const desc = (e.description || '').toLowerCase()
          if (desc.includes('red')) icon = '🟥'
          else icon = '🟨'
        }
        const teamName = e.team_name || (e.is_home ? m.home_team : m.away_team) || ''
        const TYPE_LABELS = {
          GOAL: 'Goal', YELLOW_CARD: 'Yellow Card', RED_CARD: 'Red Card',
          SUBSTITUTION: 'Substitution', VAR: 'VAR Review', SHOT: 'Shot',
          BIG_CHANCE: 'Big Chance', PERIOD: 'Period', PENALTY: 'Penalty',
          INJURY_TIME: 'Injury Time', MISS: 'Miss', OFFSIDE: 'Offside',
          OFFSIDE_PROVOKED: 'Offside Provoked', KEEPER_SAVE: 'Keeper Save',
          BLOCKED: 'Blocked Shot', OWN_GOAL: 'Own Goal',
        }
        let content = e.description || TYPE_LABELS[e.type] || e.type?.replace(/_/g, ' ') || 'Match Event'
        let linkTarget = null // player_id to link, separate from content
        if (e.type === 'GOAL' || e.type === 'OWN_GOAL') {
          linkTarget = e.player_id
          content = (
            <>
              {e.player_id
                ? <Link to={`/player/${e.player_id}`}>{e.player_name || 'Goal'}</Link>
                : (e.player_name || 'Goal')}
              {e.assist_name && <span style={{fontSize: '0.85em', color: 'var(--text-muted)'}}> ({e.assist_name})</span>}
            </>
          )
        } else if (e.type === 'YELLOW_CARD' || e.type === 'RED_CARD' || e.type === 'CARD') {
          content = `${e.player_name || 'Unknown'} (${e.description || TYPE_LABELS[e.type] || 'Card'})`
        } else if (e.type === 'SUBSTITUTION') {
          content = `${e.player_name || 'In'} 🟢, ${e.player_out_name || 'Out'} 🔴`
        } else if (e.type === 'SHOT' || e.type === 'BIG_CHANCE') {
          content = `${e.player_name || 'Unknown'}${e.description ? ` – ${e.description}` : ''}`
        } else if (e.type === 'INJURY_TIME') {
          let mins = ''
          if (e.extra_data) {
            try {
              const ed = typeof e.extra_data === 'string' ? JSON.parse(e.extra_data) : e.extra_data
              if (ed.length) mins = ` +${ed.length} mins`
            } catch (err) {}
          }
          content = `Injury Time${mins}`
        }

        return (
          <div key={i} className={`${s.tlEvent} ${isAway ? s.tlAway : ''}`}>
            <span className={s.tlMin}>{min}</span>
            <span className={s.tlIcon}>{icon}</span>
            <div>
              <div className={s.tlDesc}>
                {/* For GOAL/OWN_GOAL, links are already embedded inside content */}
                {linkTarget != null ? content : (
                  e.player_id ? <Link to={`/player/${e.player_id}`}>{content}</Link> : content
                )}
              </div>
              <div className={s.tlTeam}>{teamName}</div>
            </div>
          </div>
        )
      })}
    </Card>
  )
}

function EventsTimelineBar({ events }) {
  const timelineEvents = events.filter(e => ['GOAL', 'YELLOW_CARD', 'RED_CARD', 'CARD'].includes(e.type))
  const iconMap = { GOAL: '⚽', YELLOW_CARD: '🟨', RED_CARD: '🟥' }
  
  if (!timelineEvents.length) return null
  
  return (
    <div style={{ padding: '24px 20px 36px 20px', borderBottom: '1px solid var(--border)', marginBottom: '10px' }}>
      <div style={{ 
        position: 'relative', 
        height: '4px', 
        background: 'var(--border)', 
        borderRadius: '2px',
        display: 'flex',
        alignItems: 'center'
      }}>
        {/* 0, HT, 90 marks */}
        <div style={{ position: 'absolute', left: 0, top: '12px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>0'</div>
        <div style={{ position: 'absolute', right: 0, top: '12px', fontSize: '0.75rem', color: 'var(--text-muted)' }}>90'</div>
        <div style={{ position: 'absolute', left: '50%', top: '12px', fontSize: '0.75rem', color: 'var(--text-muted)', transform: 'translateX(-50%)' }}>HT</div>
        <div style={{ position: 'absolute', left: '50%', top: '-2px', height: '8px', width: '2px', background: 'var(--text-muted)', transform: 'translateX(-50%)' }} />
        
        {timelineEvents.map((e, i) => {
          const pct = Math.min((e.minute / 90) * 100, 100)
          const isHome = e.is_home
          
          let icon = iconMap[e.type] || '•'
          if (e.type === 'CARD') {
            const desc = (e.description || '').toLowerCase()
            icon = desc.includes('red') ? '🟥' : '🟨'
          }

          return (
            <div 
              key={i}
              style={{
                position: 'absolute',
                left: `${pct}%`,
                top: isHome ? '-22px' : '6px',
                transform: 'translateX(-50%)',
                fontSize: '14px',
                cursor: 'help'
              }}
              title={`${e.minute}' - ${e.player_name || 'Unknown'}`}
            >
              {icon}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function StatsTab({ data, m }) {
  const teamStats = data.team_stats || []
  if (!teamStats.length) return <Card><EmptyState emoji="📈" title="No stats" /></Card>

  const hid = m.home_team_id
  const periods = ['full_time', 'first_half', 'second_half']
  const periodLabels = { full_time: 'Full Time', first_half: 'First Half', second_half: 'Second Half' }

  const STATS = [
    { key: 'possession', label: 'Possession %', bar: true },
    { key: 'expected_goals', label: 'xG', fmt: v => parseFloat(v).toFixed(2), bar: true },
    { key: 'shots', label: 'Shots', bar: true },
    { key: 'shots_on_target', label: 'Shots on Target', bar: true },
    { key: 'shots_off_target', label: 'Shots off Target', bar: true },
    { key: 'hit_woodwork', label: 'Woodwork Hits', bar: true },
    { key: 'big_chances', label: 'Big Chances', bar: true },
    { key: 'big_chances_missed', label: 'Big Chances Missed', bar: true },
    { key: 'pass_accuracy', label: 'Pass Accuracy %', bar: true },
    { key: 'total_passes', label: 'Total Passes', bar: true },
    { key: 'through_balls', label: 'Through Balls', bar: true },
    { key: 'errors_lead_to_shot', label: 'Errors → Shot', bar: true },
    { key: 'corners', label: 'Corners', bar: true },
    { key: 'offsides', label: 'Offsides', bar: true },
    { key: 'fouls', label: 'Fouls', bar: true },
    { key: 'yellow_cards', label: 'Yellow Cards', bar: true },
    { key: 'goalkeeper_saves', label: 'GK Saves', bar: true },
  ]

  return (
    <>
      {periods.map(period => {
        const ps = teamStats.filter(t => t.period === period)
        if (!ps.length) return null
        const homeS = ps.find(t => t.team_id === hid) || {}
        const awayS = ps.find(t => t.team_id !== hid) || {}

        const rows = STATS.filter(st => homeS[st.key] != null)
        if (!rows.length) return null

        return (
          <Card key={period}>
            <CardHeader>{periodLabels[period]}</CardHeader>
            <div className={s.statsTeamRow}>
              <span>{m.home_team}</span><span>{m.away_team}</span>
            </div>
            {rows.map(st => {
              const hv = homeS[st.key] ?? 0
              const av = awayS[st.key] ?? 0
              const display = st.fmt ? st.fmt : v => v
              const total = parseFloat(hv) + parseFloat(av)
              const hPct = total > 0 ? parseFloat(hv) / total * 100 : 50
              return (
                <div key={st.key} className={s.statRow}>
                  <div>
                    <div className={s.statVal}>{display(hv)}</div>
                    {st.bar && total > 0 && (
                      <div className={s.statBarWrap}>
                        <div className={s.statBar} style={{width:`${hPct}%`}} />
                      </div>
                    )}
                  </div>
                  <div className={s.statLabel}>{st.label}</div>
                  <div style={{textAlign:'right'}}>
                    <div className={s.statVal}>{display(av)}</div>
                    {st.bar && total > 0 && (
                      <div className={s.statBarWrap}>
                        <div className={`${s.statBar} ${s.statBarAway}`} style={{width:`${100-hPct}%`}} />
                      </div>
                    )}
                  </div>
                </div>
              )
            })}
          </Card>
        )
      })}
    </>
  )
}

function ShotmapTab({ shots, m }) {
  if (shots === null) return <Card><Spinner /></Card>
  return (
    <Card>
      <CardHeader>Shot Map <Badge>{shots.length} shots</Badge></CardHeader>
      {!shots.length
        ? <EmptyState emoji="🎯" title="No shot data" text="Shot data may not be available for this match." />
        : <ShotmapCanvas shots={shots} homeName={m.home_team} awayName={m.away_team} />
      }
    </Card>
  )
}

function LineupsTab({ data, m }) {
  const lineups = data.lineups || []
  const unavail = data.unavailable || []
  if (!lineups.length) return <Card><EmptyState emoji="👕" title="No lineup data" /></Card>

  const hid = m.home_team_id
  const homeL = lineups.filter(p => p.team_id === hid)
  const awayL = lineups.filter(p => p.team_id !== hid)
  const homeU = unavail.filter(p => p.is_home)
  const awayU = unavail.filter(p => !p.is_home)
  const confirmed = lineups[0]?.lineup_confirmed
  const hFmt = homeL[0]?.formation || ''
  const aFmt = awayL[0]?.formation || ''
  const hasStarters = homeL.some(p => p.is_starter) && awayL.some(p => p.is_starter)

  const Side = ({ label, teamId, players, injured, formation }) => {
    const starters = players.filter(p => p.is_starter)
    const subs     = players.filter(p => !p.is_starter)
    return (
      <div className={s.lineupSide}>
        <div className={s.lineupTeamHeader}>
          <Link to={`/team/${teamId}`} className={s.lineupTeamName}>{label}</Link>
          {formation && <span className={s.formation}>{formation}</span>}
        </div>
        <div className={s.lineupSectionLabel}>Starting XI</div>
        {starters.map(p => <PlayerPill key={p.player_id || p.player_name} p={p} />)}
        {subs.length > 0 && <>
          <div className={s.lineupSectionLabel}>Substitutes</div>
          {subs.map(p => <PlayerPill key={p.player_id || p.player_name} p={p} />)}
        </>}
        {injured.length > 0 && <>
          <div className={s.lineupSectionLabel}>Unavailable 🤕</div>
          {injured.map((p, i) => (
            <div key={i} className={s.injuredRow}>
              <span className={s.jerseyNum}></span>
              {p.player_id ? <Link to={`/player/${p.player_id}`} className={s.injuredName}>{p.player_name || 'Unknown'}</Link>
                : <span className={s.injuredName}>{p.player_name || 'Unknown'}</span>}
              {p.reason && <span className={s.injuredReason}>{p.reason}</span>}
            </div>
          ))}
        </>}
      </div>
    )
  }

  return (
    <>
      {hasStarters && (
        <Card>
          <CardHeader>
            Visual Pitch
            {confirmed && <Badge variant="green">✓ Confirmed</Badge>}
          </CardHeader>
          <PitchLineup
            homeLineup={homeL}
            awayLineup={awayL}
            homeFormation={hFmt}
            awayFormation={aFmt}
            homeTeam={m.home_team || 'Home'}
            awayTeam={m.away_team || 'Away'}
            homeTeamId={hid}
            awayTeamId={m.away_team_id}
          />
        </Card>
      )}
      <Card>
        <CardHeader>
          Lineups
          {confirmed && <Badge variant="green">✓ Confirmed</Badge>}
        </CardHeader>
        <div className={s.lineupGrid}>
          <Side label={m.home_team || 'Home'} teamId={hid} players={homeL} injured={homeU} formation={hFmt} />
          <div className={s.lineupDivider} />
          <Side label={m.away_team || 'Away'} teamId={m.away_team_id} players={awayL} injured={awayU} formation={aFmt} />
        </div>
      </Card>
    </>
  )
}

function PlayerPill({ p }) {
  return (
    <div className={s.playerPill}>
      <span className={s.jerseyNum}>{p.jersey_number ?? ''}</span>
      {p.player_id && (
        <ProxyImage 
          type="player" 
          id={p.player_id} 
          alt={p.player_name} 
          style={{width:24, height:24, borderRadius:'50%', objectFit:'cover', marginRight:8, background:'var(--bg-primary)'}}
        />
      )}
      {p.player_id
        ? <Link to={`/player/${p.player_id}`} className={s.pillName}>{p.player_name || `Player ${p.player_id}`}</Link>
        : <span className={s.pillName}>{p.player_name || 'Unknown'}</span>
      }
      <span className={s.pillPos}>{p.position || ''}</span>
    </div>
  )
}

function PlayersTab({ data, m }) {
  const nav = useNavigate()
  const players = data.players || []
  if (!players.length) return <Card><EmptyState emoji="👤" title="No player data" /></Card>

  const hid = m.home_team_id
  const homeP = players.filter(p => p.team_id === hid)
  const awayP = players.filter(p => p.team_id !== hid)

  const TeamTable = ({ label, teamId, ps }) => !ps.length ? null : (
    <Card>
      <CardHeader><Link to={`/team/${teamId}`} style={{color:'inherit'}}>{label}</Link></CardHeader>
      <div style={{overflowX:'auto'}}>
        <table className={s.pTable}>
          <thead><tr>
            <th>Player</th><th>Rating</th><th>Min</th><th>G</th><th>A</th>
            <th>Shots</th><th>xG</th><th>Passes</th><th>Touches</th><th>Saves</th><th>Aer W/L</th><th>Fouls</th>
          </tr></thead>
          <tbody>
            {ps.map(p => {
              const rating = p.rating ? parseFloat(p.rating).toFixed(1) : '–'
              const rc = p.rating >= 7.5 ? 'var(--green)' : p.rating >= 6.5 ? 'var(--text-primary)' : 'var(--red)'
              return (
                <tr key={p.player_id} onClick={() => nav(`/player/${p.player_id}`)} style={{cursor:'pointer'}}>
                  <td style={{display:'flex', alignItems:'center', gap:8}}>
                    <ProxyImage 
                      type="player" 
                      id={p.player_id} 
                      alt={p.player_name} 
                      fallback={<div style={{width:24,height:24,borderRadius:'50%',background:'var(--bg-primary)',display:'flex',alignItems:'center',justifyContent:'center',fontSize:'0.8rem'}}>👤</div>}
                      style={{width:24,height:24,borderRadius:'50%',objectFit:'cover'}}
                    />
                    <Link to={`/player/${p.player_id}`} onClick={e=>e.stopPropagation()} className={s.pName}>{p.player_name || `Player ${p.player_id}`}</Link>
                  </td>
                  <td style={{color:rc,fontWeight:800}}>{rating}</td>
                  <td>{p.minutes_played ?? '–'}</td>
                  <td>{p.goals ?? 0}</td>
                  <td>{p.assists ?? 0}</td>
                  <td>{p.total_shots ?? 0}</td>
                  <td>{p.expected_goals ? parseFloat(p.expected_goals).toFixed(2) : '–'}</td>
                  <td>{p.accurate_passes ?? 0}/{p.total_passes ?? 0}</td>
                  <td>{p.touches ?? 0}</td>
                  <td>{p.saves ?? 0}</td>
                  <td>{p.aerial_won ?? 0}/{p.aerial_lost ?? 0}</td>
                  <td>{p.fouls ?? 0}/{p.was_fouled ?? 0}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </Card>
  )

  return (
    <>
      <TeamTable label={m.home_team || 'Home'} teamId={hid} ps={homeP} />
      <TeamTable label={m.away_team || 'Away'} teamId={m.away_team_id} ps={awayP} />
    </>
  )
}

function OddsTab({ m, data }) {
  const closing = m.all_odds || []
  const pred = m.prob_home ? m : null

  const bookies = [...new Set(closing.map(o => o.bookmaker))].sort()
  const defaultBookie = bookies.find(b => b.toLowerCase() === 'oddssafari-consensus') || bookies.find(b => b.toLowerCase() === 'pinnacle') || bookies[0]
  const [selectedBookie, setSelectedBookie] = useState(defaultBookie)

  useEffect(() => {
    if (!selectedBookie && defaultBookie) setSelectedBookie(defaultBookie)
  }, [defaultBookie, selectedBookie])

  if (closing.length === 0 && !pred) {
    return <Card><EmptyState emoji="💰" title="No odds data" text="Odds were not harvested for this match." /></Card>
  }

  const market1x2 = closing.filter(o => o.kind && o.kind.toLowerCase() === '1x2')
  const bestBookie = market1x2.length > 0
    ? (market1x2.find(o => o.bookmaker.toLowerCase() === 'oddssafari-consensus') || market1x2[0]).bookmaker
    : null

  let oddsH, oddsD, oddsA
  if (bestBookie) {
    oddsH = market1x2.find(o => o.bookmaker === bestBookie && o.selection?.toLowerCase() === 'home')
    oddsD = market1x2.find(o => o.bookmaker === bestBookie && o.selection?.toLowerCase() === 'draw')
    oddsA = market1x2.find(o => o.bookmaker === bestBookie && o.selection?.toLowerCase() === 'away')
  }

  const toImplied = p => p ? parseFloat((1 / p * 100).toFixed(2)) : null
  const hProb = toImplied(oddsH?.price)
  const dProb = toImplied(oddsD?.price)
  const aProb = toImplied(oddsA?.price)
  const rawSum = (hProb || 0) + (dProb || 0) + (aProb || 0)
  const normH = rawSum > 0 ? parseFloat((hProb / rawSum * 100).toFixed(1)) : null
  const normD = rawSum > 0 ? parseFloat((dProb / rawSum * 100).toFixed(1)) : null
  const normA = rawSum > 0 ? parseFloat((aProb / rawSum * 100).toFixed(1)) : null

  const oddsBttsYes = closing.find(o => o.bookmaker === bestBookie && (
    (o.kind?.toLowerCase() === 'btts' && o.selection?.toLowerCase() === 'yes') ||
    (o.kind?.toLowerCase() === 'both teams to score' && o.selection?.toLowerCase() === 'yes')
  ))
  const oddsBttsNo = closing.find(o => o.bookmaker === bestBookie && (
    (o.kind?.toLowerCase() === 'btts' && o.selection?.toLowerCase() === 'no') ||
    (o.kind?.toLowerCase() === 'both teams to score' && o.selection?.toLowerCase() === 'no')
  ))
  const bkProbBttsYesRaw = toImplied(oddsBttsYes?.price)
  const bkProbBttsNoRaw = toImplied(oddsBttsNo?.price)
  const rawSumBtts = (bkProbBttsYesRaw || 0) + (bkProbBttsNoRaw || 0)
  const normBttsYes = rawSumBtts > 0 ? parseFloat((bkProbBttsYesRaw / rawSumBtts * 100).toFixed(1)) : null
  const normBttsNo = rawSumBtts > 0 ? parseFloat((bkProbBttsNoRaw / rawSumBtts * 100).toFixed(1)) : null

  const ht = m.home_team || 'Home'
  const at = m.away_team || 'Away'

  const outcomes = [
    { label: ht, bkOdds: oddsH?.price, bkProb: normH, aiProb: pred ? parseFloat(pred.prob_home) : null, color: 'var(--green)' },
    { label: 'Draw',   bkOdds: oddsD?.price, bkProb: normD, aiProb: pred ? parseFloat(pred.prob_draw) : null, color: 'var(--text-secondary)' },
    { label: at, bkOdds: oddsA?.price, bkProb: normA, aiProb: pred ? parseFloat(pred.prob_away) : null, color: 'var(--orange)' },
  ]

  const aiProbBttsYes = pred && pred.prob_btts ? parseFloat(pred.prob_btts) : null
  const aiProbBttsNo = aiProbBttsYes != null ? parseFloat((100 - aiProbBttsYes).toFixed(1)) : null
  
  const outcomesBtts = [
    { label: 'Yes', bkOdds: oddsBttsYes?.price, bkProb: normBttsYes, aiProb: aiProbBttsYes, color: 'var(--green)' },
    { label: 'No',  bkOdds: oddsBttsNo?.price, bkProb: normBttsNo, aiProb: aiProbBttsNo, color: 'var(--orange)' },
  ]

  const bkLabel = bestBookie === 'oddssafari-consensus' ? 'Consensus' : bestBookie

  let parsedScoreGrid = null
  try {
    parsedScoreGrid = typeof pred?.score_probabilities === 'string' 
      ? JSON.parse(pred.score_probabilities) 
      : pred?.score_probabilities
  } catch (e) {
    console.error("Failed to parse score_probabilities", e)
  }

  return (
    <>
      {/* ── Main 1X2 Comparison Card ── */}
      <Card>
        <div className={s.oddsSectionLabel}>
          <span>Match Winner (1X2)</span>
          {bkLabel && <span className={s.bookiePill}>{bkLabel.toLowerCase().includes('consensus') ? 'Consensus' : bkLabel} Odds</span>}
        </div>

        {/* Three outcome columns */}
        <div className={s.oddsCompareGrid}>
          {outcomes.map(o => {
            const diff = (o.aiProb != null && o.bkProb != null) ? o.aiProb - o.bkProb : null
            const isValue = diff != null && diff > 2
            return (
              <div key={o.label} className={s.oddsCompareCol}>
                <div className={s.oddsColTeam}>{o.label}</div>
                {/* Bookmaker odds */}
                {o.bkOdds && (
                  <div className={s.oddsDecimal} style={{ color: o.color }}>{o.bkOdds}</div>
                )}
                <div className={s.oddsRowSub}>
                  {o.bkProb != null && <span className={s.bkProb}>{o.bkProb}%<span className={s.tag}>BK</span></span>}
                  {o.aiProb != null && <span className={s.aiProb}>{o.aiProb}%<span className={s.tag}>AI</span></span>}
                </div>
                {diff != null && (
                  <div className={`${s.diffBadge} ${isValue ? s.diffValue : ''}`}>
                    {diff > 0 ? '+' : ''}{diff.toFixed(1)}%
                    {isValue && <span className={s.valueTick}> ✓ Value</span>}
                  </div>
                )}
              </div>
            )
          })}
        </div>

        {/* Combined probability bar */}
        {(normH || (pred && pred.prob_home)) && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', margin: '0 20px 12px' }}>
            {normH && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <div style={{ width: '85px', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>📊 Bookie</div>
                <div className={s.probBar} style={{ flex: 1, margin: 0 }}>
                  <div className={s.probSegH} style={{ width: `${normH}%` }} title={`${ht} ${normH}%`}>
                    {normH > 12 && <span>{normH}%</span>}
                  </div>
                  <div className={s.probSegD} style={{ width: `${normD}%` }} title={`Draw ${normD}%`}>
                    {normD > 8 && <span>{normD}%</span>}
                  </div>
                  <div className={s.probSegA} style={{ width: `${normA}%` }} title={`${at} ${normA}%`}>
                    {normA > 12 && <span>{normA}%</span>}
                  </div>
                </div>
              </div>
            )}
            
            {pred && pred.prob_home && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <div style={{ width: '85px', fontSize: '0.65rem', fontWeight: 700, color: 'var(--accent)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>🤖 AI Model</div>
                <div className={s.probBar} style={{ flex: 1, margin: 0, opacity: 0.9 }}>
                  <div className={s.probSegH} style={{ width: `${pred.prob_home}%` }}>
                    {parseFloat(pred.prob_home) > 12 && <span>{pred.prob_home}%</span>}
                  </div>
                  <div className={s.probSegD} style={{ width: `${pred.prob_draw}%` }}>
                    {parseFloat(pred.prob_draw) > 8 && <span>{pred.prob_draw}%</span>}
                  </div>
                  <div className={s.probSegA} style={{ width: `${pred.prob_away}%` }}>
                    {parseFloat(pred.prob_away) > 12 && <span>{pred.prob_away}%</span>}
                  </div>
                </div>
              </div>
            )}
            
            <div className={s.probLabels} style={{ marginTop: '4px', paddingLeft: '97px' }}>
              <span>{ht}</span><span>Draw</span><span>{at}</span>
            </div>
          </div>
        )}
      </Card>

      {/* ── BTTS Comparison Card ── */}
      {((oddsBttsYes && oddsBttsNo) || (pred && pred.prob_btts)) && (
        <Card>
          <div className={s.oddsSectionLabel}>
            <span>Both Teams to Score</span>
            {bkLabel && <span className={s.bookiePill}>{bkLabel.toLowerCase().includes('consensus') ? 'Consensus' : bkLabel} Odds</span>}
          </div>

          <div className={s.oddsCompareGrid} style={{ gridTemplateColumns: '1fr 1fr' }}>
            {outcomesBtts.map(o => {
              const diff = (o.aiProb != null && o.bkProb != null) ? o.aiProb - o.bkProb : null
              const isValue = diff != null && diff > 2
              return (
                <div key={o.label} className={s.oddsCompareCol}>
                  <div className={s.oddsColTeam}>{o.label}</div>
                  {o.bkOdds && (
                    <div className={s.oddsDecimal} style={{ color: o.color }}>{o.bkOdds}</div>
                  )}
                  <div className={s.oddsRowSub}>
                    {o.bkProb != null && <span className={s.bkProb}>{o.bkProb}%<span className={s.tag}>BK</span></span>}
                    {o.aiProb != null && <span className={s.aiProb}>{o.aiProb}%<span className={s.tag}>AI</span></span>}
                  </div>
                  {diff != null && (
                    <div className={`${s.diffBadge} ${isValue ? s.diffValue : ''}`}>
                      {diff > 0 ? '+' : ''}{diff.toFixed(1)}%
                      {isValue && <span className={s.valueTick}> ✓ Value</span>}
                    </div>
                  )}
                </div>
              )
            })}
          </div>

          {/* BTTS Probability Bar */}
          {(normBttsYes || aiProbBttsYes) && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', margin: '0 20px 12px' }}>
              {normBttsYes && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <div style={{ width: '85px', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>📊 Bookie</div>
                  <div className={s.probBar} style={{ flex: 1, margin: 0 }}>
                    <div className={s.probSegH} style={{ width: `${normBttsYes}%` }} title={`Yes ${normBttsYes}%`}>
                      {normBttsYes > 12 && <span>{normBttsYes}%</span>}
                    </div>
                    <div className={s.probSegA} style={{ width: `${normBttsNo}%` }} title={`No ${normBttsNo}%`}>
                      {normBttsNo > 12 && <span>{normBttsNo}%</span>}
                    </div>
                  </div>
                </div>
              )}
              
              {aiProbBttsYes && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <div style={{ width: '85px', fontSize: '0.65rem', fontWeight: 700, color: 'var(--accent)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>🤖 AI Model</div>
                  <div className={s.probBar} style={{ flex: 1, margin: 0, opacity: 0.9 }}>
                    <div className={s.probSegH} style={{ width: `${aiProbBttsYes}%` }}>
                      {aiProbBttsYes > 12 && <span>{aiProbBttsYes}%</span>}
                    </div>
                    <div className={s.probSegA} style={{ width: `${aiProbBttsNo}%` }}>
                      {aiProbBttsNo > 12 && <span>{aiProbBttsNo}%</span>}
                    </div>
                  </div>
                </div>
              )}
              
              <div className={s.probLabels} style={{ marginTop: '4px', paddingLeft: '97px', display: 'flex', justifyContent: 'space-between' }}>
                <span>Yes</span><span>No</span>
              </div>
            </div>
          )}
        </Card>
      )}

      {/* ── Score Heatmap ── */}
      {parsedScoreGrid && Object.keys(parsedScoreGrid).length > 0 && (
        <Card>
          <ScorelineHeatmap
            scoreGrid={parsedScoreGrid}
            homeTeam={m.home_team || 'Home'}
            awayTeam={m.away_team || 'Away'}
            xgHome={pred?.pred_xg_home}
            xgAway={pred?.pred_xg_away}
          />
        </Card>
      )}


      {/* ── All Markets (bookie selector) ── */}
      {bookies.length > 0 && (
        <Card>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '16px 20px', borderBottom: '1px solid var(--border)' }}>
            <h3 style={{ margin: 0, fontSize: '1rem' }}>All Markets</h3>
            <select
              value={selectedBookie || ''}
              onChange={e => setSelectedBookie(e.target.value)}
              className={s.filterSelectDark}
            >
              {bookies.map(b => <option key={b} value={b}>{b.toLowerCase().includes('consensus') ? 'Consensus' : b}</option>)}
            </select>
          </div>
          <div style={{ padding: '20px' }}>
            <AllMarketsView odds={closing} bookmaker={selectedBookie} />
          </div>
        </Card>
      )}
    </>
  )
}

function AllMarketsView({ odds, bookmaker }) {
  if (!bookmaker) return null
  
  const bOdds = odds.filter(o => o.bookmaker === bookmaker)
  
  const grouped = {}
  bOdds.forEach(o => {
    let key = o.market || o.kind || 'Other'
    if (o.market) {
      key = o.market.replace(/_(OVER|UNDER|HOME|AWAY|DRAW|YES|NO|EVEN|ODD)_/i, '_').replace(/_(OVER|UNDER|HOME|AWAY|DRAW|YES|NO|EVEN|ODD)$/i, '')
    }
    if (!grouped[key]) grouped[key] = []
    grouped[key].push(o)
  })

  return (
    <div style={{display:'flex',flexDirection:'column',gap:'24px'}}>
      {Object.entries(grouped).map(([market, selections]) => (
        <div key={market}>
          <div style={{fontSize:'0.85rem',fontWeight:700,textTransform:'uppercase',color:'var(--text-muted)',marginBottom:'10px',borderBottom:'1px solid var(--border)',paddingBottom:'6px'}}>
            {market.replace(/_/g, ' ')}
          </div>
          <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fill, minmax(120px, 1fr))',gap:'10px'}}>
            {selections.sort((a,b) => (a.selection || '').localeCompare(b.selection || '')).map((s, i) => (
              <div key={i} style={{background:'var(--bg-primary)',padding:'10px',borderRadius:'6px',display:'flex',justifyContent:'space-between',alignItems:'center'}}>
                <span style={{fontSize:'0.85rem',color:'var(--text-secondary)'}}>
                  {s.selection || s.outcome} {s.line != null ? s.line : ''}
                </span>
                <span style={{fontWeight:700,color:'var(--accent)'}}>{s.price || s.odds}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

function H2HTab({ h2h, m }) {
  const nav = useNavigate()
  if (!h2h) return <Card><Spinner /></Card>

  const matches   = (h2h.matches   || []).filter(mx => mx.id !== m.id)
  const homeForm  = (h2h.home_form || []).filter(mx => mx.id !== m.id)
  const awayForm  = (h2h.away_form || []).filter(mx => mx.id !== m.id)

  const homeWins  = matches.filter(mx => {
    const homeScored = mx.home_team_id === m.home_team_id ? mx.home_score : mx.away_score
    const awayScored = mx.home_team_id === m.home_team_id ? mx.away_score : mx.home_score
    return homeScored > awayScored
  }).length
  const awayWins  = matches.filter(mx => {
    const homeScored = mx.home_team_id === m.home_team_id ? mx.home_score : mx.away_score
    const awayScored = mx.home_team_id === m.home_team_id ? mx.away_score : mx.home_score
    return awayScored > homeScored
  }).length
  const draws = matches.length - homeWins - awayWins

  const total = matches.length || 1
  const homePct = Math.round(homeWins / total * 100)
  const drawPct = Math.round(draws / total * 100)
  const awayPct = Math.round(awayWins / total * 100)

  const FormBadge = ({ result }) => {
    const colors = { W: 'var(--green)', D: 'hsl(224,20%,45%)', L: 'var(--red)' }
    return (
      <span style={{
        display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        width: 24, height: 24, borderRadius: '50%',
        background: colors[result] || 'var(--bg-secondary)',
        color: 'white', fontWeight: 800, fontSize: '0.7rem'
      }}>{result}</span>
    )
  }

  const calcForm = (teamId, recentMatches) => {
    return recentMatches.slice(0, 5).map(mx => {
      const isHome = mx.home_team_id === teamId
      const scored  = isHome ? mx.home_score : mx.away_score
      const conceded = isHome ? mx.away_score : mx.home_score
      if (scored > conceded) return 'W'
      if (scored < conceded) return 'L'
      return 'D'
    })
  }

  const hBadges = calcForm(m.home_team_id, homeForm)
  const aBadges = calcForm(m.away_team_id, awayForm)

  return (
    <>
      {/* Win/Draw/Loss bar */}
      <Card>
        <CardHeader>Head-to-Head Record ({matches.length} matches)</CardHeader>
        <div style={{ padding: '16px 20px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6, fontSize: '0.85rem' }}>
            <span style={{ color: 'var(--accent)', fontWeight: 700 }}>{m.home_team}: {homeWins}W</span>
            <span style={{ color: 'var(--text-muted)' }}>Draws: {draws}</span>
            <span style={{ color: 'hsl(0,70%,60%)', fontWeight: 700 }}>{m.away_team}: {awayWins}W</span>
          </div>
          <div style={{ display: 'flex', borderRadius: 6, overflow: 'hidden', height: 12 }}>
            <div style={{ width: `${homePct}%`, background: 'var(--accent)', transition: 'width 0.6s' }} />
            <div style={{ width: `${drawPct}%`, background: 'hsl(224,20%,35%)' }} />
            <div style={{ width: `${awayPct}%`, background: 'hsl(0,70%,50%)', transition: 'width 0.6s' }} />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 6, fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            <span>{homePct}%</span>
            <span>{drawPct}%</span>
            <span>{awayPct}%</span>
          </div>
        </div>
      </Card>

      {/* Recent form for each team */}
      {(hBadges.length > 0 || aBadges.length > 0) && (
        <Card>
          <CardHeader>Recent Form (last 5)</CardHeader>
          <div style={{ padding: '12px 20px', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
            <div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: 8 }}>{m.home_team}</div>
              <div style={{ display: 'flex', gap: 6 }}>
                {hBadges.map((r, i) => <FormBadge key={i} result={r} />)}
                {hBadges.length === 0 && <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>No data</span>}
              </div>
            </div>
            <div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: 8 }}>{m.away_team}</div>
              <div style={{ display: 'flex', gap: 6 }}>
                {aBadges.map((r, i) => <FormBadge key={i} result={r} />)}
                {aBadges.length === 0 && <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>No data</span>}
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* Past encounters */}
      <Card>
        <CardHeader>Previous Encounters</CardHeader>
        {matches.length === 0 ? (
          <EmptyState emoji="🆚" title="No previous encounters found" />
        ) : (
          <div>
            {matches.slice(0, 10).map(mx => {
              const date = mx.event_date ? new Date(mx.event_date).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : ''
              const hScore = mx.home_score ?? '–'
              const aScore = mx.away_score ?? '–'
              return (
                <div key={mx.id} style={{
                  display: 'flex', alignItems: 'center', gap: 8,
                  padding: '10px 16px', borderBottom: '1px solid var(--border)',
                  fontSize: '0.84rem', cursor: 'pointer'
                }} onClick={() => nav(`/match/${mx.id}`)}>
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem', minWidth: 80 }}>{date}</span>
                  <span style={{ flex: 1, textAlign: 'right', fontWeight: 500 }}>{mx.home_team}</span>
                  <span style={{
                    padding: '2px 10px', background: 'var(--bg-secondary)',
                    borderRadius: 4, fontWeight: 800, fontVariantNumeric: 'tabular-nums',
                    fontSize: '0.9rem', whiteSpace: 'nowrap'
                  }}>{hScore} – {aScore}</span>
                  <span style={{ flex: 1, fontWeight: 500 }}>{mx.away_team}</span>
                  {mx.league && <span style={{ color: 'var(--text-muted)', fontSize: '0.72rem' }}>{mx.league}</span>}
                </div>
              )
            })}
          </div>
        )}
      </Card>
    </>
  )
}
