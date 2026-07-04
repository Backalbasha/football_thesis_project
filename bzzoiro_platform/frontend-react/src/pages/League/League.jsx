import { useState, useEffect, useCallback } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { fetchLeagues, fetchSeasons, fetchRounds, fetchStandings, fetchLeagueMatches, fetchSeasonStructure } from '../../api'
import MatchRow from '../../components/MatchRow/MatchRow'
import { Spinner, EmptyState, Card, CardHeader, Tabs, ProxyImage } from '../../components/Shared'
import KnockoutBracket from '../../components/KnockoutBracket/KnockoutBracket'
import s from './League.module.css'

const ALL_TAB_DEFS = [
  { id: 'standings',  label: '📊 Standings' },
  { id: 'matches',    label: '🗓 Matches' },
  { id: 'knockouts',  label: '⚔️ Knockouts' },
]

function formatSeason(name, year) {
  if (!name && !year) return '';
  
  const match = name?.match(/(\d{2})\/(\d{2})$/);
  if (match) {
    const y1 = parseInt(match[1]);
    const y2 = parseInt(match[2]);
    const p1 = y1 > 50 ? 1900 : 2000;
    const p2 = y2 > 50 ? 1900 : 2000;
    return `${p1 + y1}/${p2 + y2}`;
  }
  
  const match4 = name?.match(/(\d{4})\/(\d{4})/);
  if (match4) {
    return `${match4[1]}/${match4[2]}`;
  }

  if (year) {
    if (/^\d{2}\/\d{2}$/.test(year)) {
      const [y1, y2] = year.split('/');
      return `20${y1}/20${y2}`;
    }
    if (/^\d{4}\/\d{4}$/.test(year)) return year;
    return year;
  }
  
  return name;
}

function GroupTable({ groupName, rows, nav }) {
  return (
    <Card>
      <CardHeader>
        <span>{groupName}</span>
      </CardHeader>
      <div className={s.tableWrap}>
        <table className={s.table}>
          <thead>
            <tr>
              <th className={s.thRank}>#</th>
              <th className={s.thTeam}>Team</th>
              <th className={s.thNum}>P</th>
              <th className={s.thNum} style={{color:'var(--green)'}}>W</th>
              <th className={s.thNum}>D</th>
              <th className={s.thNum} style={{color:'var(--red)'}}>L</th>
              <th className={s.thNum}>GF</th>
              <th className={s.thNum}>GA</th>
              <th className={s.thNum}>GD</th>
              <th className={s.thNum}>Pts</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => {
              const gd = row.goal_diff > 0 ? `+${row.goal_diff}` : row.goal_diff
              const gdColor = row.goal_diff > 0 ? 'var(--green)' : row.goal_diff < 0 ? 'var(--red)' : undefined
              const isQual = i < 2
              return (
                <tr
                  key={row.team_id}
                  className={`${s.tr} ${isQual ? s.zoneUcl : ''}`}
                  title={isQual ? 'Qualification zone' : ''}
                  onClick={() => nav(`/team/${row.team_id}`)}
                >
                  <td className={s.tdRank}>{row.rank}</td>
                  <td className={s.tdTeam} style={{display:'flex', alignItems:'center', gap:10}}>
                    <ProxyImage type="team" id={row.team_id} fallback={<div style={{width:24,height:24,borderRadius:'50%',background:'var(--bg-primary)',display:'flex',alignItems:'center',justifyContent:'center',fontSize:'0.6rem'}}>{row.team?.substring(0,3).toUpperCase()}</div>} style={{width:24,height:24,objectFit:'contain'}} />
                    <Link to={`/team/${row.team_id}`} onClick={e => e.stopPropagation()}>{row.team}</Link>
                  </td>
                  <td className={s.tdNum}>{row.played}</td>
                  <td className={s.tdNum} style={{color:'var(--green)'}}>{row.won}</td>
                  <td className={s.tdNum}>{row.drawn}</td>
                  <td className={s.tdNum} style={{color:'var(--red)'}}>{row.lost}</td>
                  <td className={s.tdNum}>{row.goals_for}</td>
                  <td className={s.tdNum}>{row.goals_against}</td>
                  <td className={s.tdNum} style={{color: gdColor, fontWeight: 700}}>{gd}</td>
                  <td className={s.tdPts}>{row.points}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export default function League() {
  const { id: urlId } = useParams()
  const nav = useNavigate()

  const [leagues, setLeagues]         = useState([])
  const [leagueId, setLeagueId]       = useState(urlId ? parseInt(urlId) : '')
  const [seasons, setSeasons]         = useState([])
  const [seasonId, setSeasonId]       = useState('')
  const [rounds, setRounds]           = useState([])
  const [roundNum, setRoundNum]       = useState('')
  const [table, setTable]             = useState([])
  const [groups, setGroups]           = useState({})  // { "Group A": [...rows] }
  const [tournamentType, setTournamentType] = useState('domestic')
  const [leagueInfo, setLeagueInfo]   = useState({})
  const [seasonInfo, setSeasonInfo]   = useState({})
  const [matches, setMatches]         = useState([])
  const [structure, setStructure]     = useState({ tabs: ['standings', 'matches'] })
  const [tab, setTab]                 = useState('standings')
  const [loading, setLoading]         = useState(false)

  useEffect(() => {
    fetchLeagues().then(d => setLeagues(d.leagues || [])).catch(() => {})
  }, [])

  useEffect(() => {
    if (urlId) {
      setLeagueId(parseInt(urlId))
      setSeasonId('')
      setRounds([])
      setTab('standings')
    }
  }, [urlId])

  useEffect(() => {
    if (!leagueId) return
    setMatches([])
    setTable([])
    setTournamentType('domestic')
    fetchSeasons(leagueId).then(d => {
      const s = d.seasons || []
      setSeasons(s)
      if (s.length) {
        setSeasonId(s[0].id)
      } else {
        setSeasonId(null)
        setTab('matches')
      }
    }).catch(() => {})
  }, [leagueId])

  useEffect(() => {
    if (!leagueId) return
    const currentLeague = leagues.find(l => l.id === parseInt(leagueId))
    if (currentLeague) setLeagueInfo(currentLeague)
  }, [leagueId, leagues])

  const loadStandings = useCallback(async () => {
    if (!leagueId) return
    setLoading(true)
    try {
      const data = await fetchStandings(leagueId, seasonId)
      setLeagueInfo(data.league || {})
      setSeasonInfo(data.season || {})
      setTournamentType(data.tournament_type || 'domestic')

      if (data.tournament_type === 'group_stage') {
        setGroups(data.groups || {})
        setTable([])
      } else {
        setTable(data.table || [])
        setGroups({})
      }
    } catch {
      setTable([])
      setGroups({})
    }
    finally { setLoading(false) }
  }, [leagueId, seasonId])

  const loadMatches = useCallback(async () => {
    if (!leagueId) return
    setLoading(true)
    try {
      const params = { limit: 500 }
      if (seasonId) params.season_id = seasonId
      if (roundNum) {
        const [rNum, rName] = roundNum.split('|')
        params.round_number = parseInt(rNum)
        params.round_name = rName
      }
      const data = await fetchLeagueMatches(leagueId, params)
      setMatches(data.matches || [])
    } catch { setMatches([]) }
    finally { setLoading(false) }
  }, [leagueId, seasonId, roundNum])

  useEffect(() => {
    if (!leagueId || !seasonId) return
    fetchRounds(leagueId, seasonId).then(d => setRounds(d.rounds || [])).catch(() => {})
    fetchSeasonStructure(leagueId, seasonId).then(d => {
      setStructure(d)
      const firstTab = d.tabs?.[0] || 'standings'
      setTab(prev => d.tabs?.includes(prev) ? prev : firstTab)
    }).catch(() => {})
    loadStandings()
    loadMatches()
  }, [leagueId, seasonId, loadStandings, loadMatches])

  useEffect(() => {
    if (tab === 'matches' || tab === 'knockouts') loadMatches()
  }, [tab, roundNum, loadMatches])


  const visibleTabs = ALL_TAB_DEFS.filter(t => (structure.tabs || ['standings', 'matches']).includes(t.id))



  const n = table.length
  const ucl  = Math.min(4, Math.floor(n * 0.2))
  const uel  = Math.min(6, Math.floor(n * 0.3))
  const uecl = Math.min(7, Math.floor(n * 0.35))
  const relFrom = Math.max(n - 3, ucl + 1)

  function zoneClass(i) {
    if (i < ucl)       return s.zoneUcl
    if (i < uel)       return s.zoneUel
    if (i < uecl)      return s.zoneUecl
    if (i >= relFrom)  return s.zoneRel
    return ''
  }
  function zoneTitle(i) {
    if (i < ucl)      return 'Champions League qualification'
    if (i < uel)      return 'Europa League qualification'
    if (i < uecl)     return 'Conference League qualification'
    if (i >= relFrom) return 'Relegation zone'
    return ''
  }

  const byRound = matches.reduce((acc, m) => {
    let key = 'Matches'
    if (m.round_name) {
      key = m.round_name
    } else if (m.group_name) {
      key = m.group_name
    } else if (m.round_number) {
      key = `Matchday ${m.round_number}`
    }
    if (!acc[key]) acc[key] = []
    acc[key].push(m)
    return acc
  }, {})

  const byRoundSorted = Object.entries(byRound).sort(([, aMatches], [, bMatches]) => {
    const aDate = Math.min(...aMatches.map(m => new Date(m.event_date || 0).getTime()))
    const bDate = Math.min(...bMatches.map(m => new Date(m.event_date || 0).getTime()))
    return aDate - bDate
  })

  const isGroupStage = tournamentType === 'group_stage'
  const groupEntries = Object.entries(groups)

  return (
    <div className={s.page}>
      <div className={s.header}>
        <div style={{display:'flex', alignItems:'center', gap:16}}>
          {leagueInfo.name ? (
            <h1 className={s.title} style={{display:'flex', alignItems:'center', gap:12}}>
              <ProxyImage type="league" id={leagueInfo.id} alt={leagueInfo.name} fallback="🏆" style={{height: 32, width: 32, objectFit:'contain'}} /> 
              {leagueInfo.name}
            </h1>
          ) : (
            <h1 className={s.title}>🏆 League</h1>
          )}
          {seasonInfo.year && <p className={s.subtitle}>{formatSeason(seasonInfo.name, seasonInfo.year)}</p>}
        </div>
        <div className={s.filters}>
          <select className={s.select} value={leagueId} onChange={e => nav(`/league/${e.target.value}`)}>
            <option value="">— Select League —</option>
            {leagues.map(l => <option key={l.id} value={l.id}>{l.country ? `${l.country} – ` : ''}{l.name}</option>)}
          </select>
          {seasons.length > 0 && (
            <select className={s.select} value={seasonId} onChange={e => { setSeasonId(e.target.value); setRoundNum(''); }}>
              {seasons.map(st => <option key={st.id} value={st.id}>{formatSeason(st.name, st.year) || `Season ${st.id}`}</option>)}
            </select>
          )}
          {rounds.length > 1 && (
            <select className={s.select} value={roundNum} onChange={e => { setRoundNum(e.target.value); setTab('matches'); }}>
              <option value="">All Matchdays</option>
              {rounds.map(r => <option key={r.key} value={r.key}>{r.display}</option>)}
            </select>
          )}
        </div>
      </div>

      <Tabs 
        tabs={visibleTabs}
        active={tab} 
        onSelect={setTab} 
      />

      {/* ── Standings Tab ───────────────────────────────── */}
      {tab === 'standings' && (
        loading ? <Card><Spinner /></Card>
        : isGroupStage ? (
          <>
            {/* Group stage: render each group as separate table */}
            {groupEntries.length === 0 ? (
              <Card><EmptyState emoji="📋" title="No group stage data yet" /></Card>
            ) : (
              <div className={s.groupGrid}>
                {groupEntries.map(([gname, grows]) => (
                  <GroupTable key={gname} groupName={gname} rows={grows} nav={nav} />
                ))}
              </div>
            )}
          </>
        ) : (
          <Card>
            <CardHeader>
              <span>{leagueInfo.name || 'Standings'}</span>
              <div className={s.zoneLegend}>
                <span className={s.zoneDot} style={{background:'var(--ucl-color)'}} /> UCL
                <span className={s.zoneDot} style={{background:'var(--uel-color)'}} /> UEL
                <span className={s.zoneDot} style={{background:'var(--uecl-color)'}} /> UECL
                <span className={s.zoneDot} style={{background:'var(--rel-color)'}} /> Rel
              </div>
            </CardHeader>
            {!table.length ? (
              <EmptyState
                emoji="📋"
                title={tournamentType === 'knockout' ? 'Knockout tournament — see Matches tab for results' : 'No data yet'}
                text={tournamentType === 'knockout' ? undefined : `Run the harvester: py bzzoiro_platform/harvester/harvest.py --league ${leagueId} --max 50`}
              />
            ) : (
              <div className={s.tableWrap}>
                <table className={s.table}>
                  <thead>
                    <tr>
                      <th className={s.thRank}>#</th>
                      <th className={s.thTeam}>Team</th>
                      <th className={s.thNum}>P</th>
                      <th className={s.thNum} style={{color:'var(--green)'}}>W</th>
                      <th className={s.thNum}>D</th>
                      <th className={s.thNum} style={{color:'var(--red)'}}>L</th>
                      <th className={s.thNum}>GF</th>
                      <th className={s.thNum}>GA</th>
                      <th className={s.thNum}>GD</th>
                      <th className={s.thNum}>Pts</th>
                    </tr>
                  </thead>
                  <tbody>
                    {table.map((row, i) => {
                      const gd = row.goal_diff > 0 ? `+${row.goal_diff}` : row.goal_diff
                      const gdColor = row.goal_diff > 0 ? 'var(--green)' : row.goal_diff < 0 ? 'var(--red)' : undefined
                      return (
                        <tr
                          key={row.team_id}
                          className={`${s.tr} ${zoneClass(i)}`}
                          title={zoneTitle(i)}
                          onClick={() => nav(`/team/${row.team_id}`)}
                        >
                          <td className={s.tdRank}>{row.rank}</td>
                          <td className={s.tdTeam} style={{display:'flex', alignItems:'center', gap:10}}>
                            <ProxyImage type="team" id={row.team_id} fallback={<div style={{width:24,height:24,borderRadius:'50%',background:'var(--bg-primary)',display:'flex',alignItems:'center',justifyContent:'center',fontSize:'0.6rem'}}>{row.team?.substring(0,3).toUpperCase()}</div>} style={{width:24,height:24,objectFit:'contain'}} />
                            <Link to={`/team/${row.team_id}`} onClick={e => e.stopPropagation()}>{row.team}</Link>
                          </td>
                          <td className={s.tdNum}>{row.played}</td>
                          <td className={s.tdNum} style={{color:'var(--green)'}}>{row.won}</td>
                          <td className={s.tdNum}>{row.drawn}</td>
                          <td className={s.tdNum} style={{color:'var(--red)'}}>{row.lost}</td>
                          <td className={s.tdNum}>{row.goals_for}</td>
                          <td className={s.tdNum}>{row.goals_against}</td>
                          <td className={s.tdNum} style={{color: gdColor, fontWeight: 700}}>{gd}</td>
                          <td className={s.tdPts}>{row.points}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        )
      )}


      {/* ── Knockouts Tab ───────────────────────────────── */}
      {tab === 'knockouts' && (
        loading ? <Card><Spinner /></Card>
        : <KnockoutBracket matches={matches} />
      )}

      {/* ── Matches Tab ───────────────────────────────── */}
      {tab === 'matches' && (
        loading ? <Card><Spinner /></Card>
        : !matches.length ? <Card><EmptyState emoji="📅" title="No matches" /></Card>
        : byRoundSorted.map(([label, ms]) => (
          <Card key={label}>
            <CardHeader>{label}</CardHeader>
            {ms.map(m => <MatchRow key={m.id} match={m} />)}
          </Card>
        ))
      )}
    </div>
  )
}
