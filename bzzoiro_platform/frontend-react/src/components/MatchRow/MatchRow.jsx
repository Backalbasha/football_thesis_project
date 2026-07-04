import { Link, useNavigate } from 'react-router-dom'
import { teamInitials } from '../../api'
import { ProxyImage } from '../Shared'
import { useEffect, useState } from 'react'
import s from './MatchRow.module.css'

function LiveTimer({ currentMinute, lastUpdated }) {
  const [display, setDisplay] = useState('');
  
  useEffect(() => {
    if (!currentMinute) {
      setDisplay('LIVE');
      return;
    }
    if (!lastUpdated) {
      setDisplay(`${currentMinute}'`);
      return;
    }
    
    const updateTime = new Date(lastUpdated).getTime();
    
    const tick = () => {
      const now = Date.now();
      const diffSecs = Math.max(0, Math.floor((now - updateTime) / 1000));
      
      const m = currentMinute + Math.floor(diffSecs / 60);
      const s = diffSecs % 60;
      setDisplay(`${m}:${s.toString().padStart(2, '0')}`);
    };
    
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [currentMinute, lastUpdated]);

  return <>{display}</>;
}

export default function MatchRow({ match: m, focusTeamId }) {
  const nav = useNavigate()
  const hasPen = m.home_score_pen != null && m.away_score_pen != null;
  const hasEt = m.home_score_et != null && m.away_score_et != null;
  const isAetOrPen = m.period === 'AET' || m.period === 'PEN' || hasPen || hasEt;
  
  const ftHs = parseInt(m.home_score || 0, 10);
  const ftAs = parseInt(m.away_score || 0, 10);
  const etHs = parseInt(m.home_score_et || 0, 10);
  const etAs = parseInt(m.away_score_et || 0, 10);
  
  let hsNum = ftHs;
  let asNum = ftAs;
  if (isAetOrPen) {
    hsNum = ftHs + (isNaN(etHs) ? 0 : etHs);
    asNum = ftAs + (isNaN(etAs) ? 0 : etAs);
  }
  
  const hs = isAetOrPen ? hsNum : (m.home_score ?? '–');
  const as = isAetOrPen ? asNum : (m.away_score ?? '–');

  const isLive = m.status === 'inprogress'
  
  let htWin = !isNaN(hsNum) && !isNaN(asNum) && hsNum > asNum
  let atWin = !isNaN(hsNum) && !isNaN(asNum) && asNum > hsNum
  if (hasPen) {
    htWin = parseInt(m.home_score_pen, 10) > parseInt(m.away_score_pen, 10);
    atWin = parseInt(m.away_score_pen, 10) > parseInt(m.home_score_pen, 10);
  }

  const htId = m.home_team_id
  const atId = m.away_team_id
  const ht   = m.home_team || `Team ${htId}`
  const at   = m.away_team || `Team ${atId}`

  let dateStr = '';
  let timeStr = '';
  if (m.event_date) {
    const dateString = m.event_date.endsWith('Z') ? m.event_date : `${m.event_date}Z`;
    const d = new Date(dateString);
    dateStr = d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' });
    timeStr = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  }

  const isFocusedTeamHome = focusTeamId === htId;
  const isFocusedTeamAway = focusTeamId === atId;

  return (
    <div onClick={() => nav(`/match/${m.id}`)} className={s.row}>
      {/* Time / Status */}
      <div className={s.timeCol}>
        {m.round_name ? <div className={s.roundBadge}>{m.round_name}</div> : 
         m.group_name ? <div className={s.roundBadge}>{m.group_name}</div> : 
         m.round_number ? <div className={s.roundBadge}>MD{m.round_number}</div> : null}
        
        {isLive ? (
          <span className={s.scoreLive}><LiveTimer currentMinute={m.current_minute} lastUpdated={m.last_updated} /></span>
        ) : (
          <span className={s.scoreTime}>{timeStr}</span>
        )}
      </div>

      {/* Teams */}
      <div className={s.teamsCol}>
        <div className={`${s.team} ${s.teamHome}`}>
          <span className={`${s.name} ${htWin ? s.winner : ''}`}>
            {isFocusedTeamHome && <span style={{color: 'var(--text-muted)', fontSize: '0.85em', fontWeight: 'bold'}}>(H) </span>}
            {ht}
          </span>
          <Link to={`/team/${htId}`} className={s.logo} onClick={e => e.stopPropagation()}>
            <ProxyImage type="team" id={htId} alt={ht} fallback={teamInitials(ht)} style={{width: '100%', height: '100%', objectFit: 'contain', padding: '3px'}} />
          </Link>
        </div>

        <div className={s.vs}>vs</div>

        <div className={`${s.team} ${s.teamAway}`}>
          <Link to={`/team/${atId}`} className={s.logo} onClick={e => e.stopPropagation()}>
            <ProxyImage type="team" id={atId} alt={at} fallback={teamInitials(at)} style={{width: '100%', height: '100%', objectFit: 'contain', padding: '3px'}} />
          </Link>
          <span className={`${s.name} ${atWin ? s.winner : ''}`}>
            {isFocusedTeamAway && <span style={{color: 'var(--text-muted)', fontSize: '0.85em', fontWeight: 'bold'}}>(A) </span>}
            {at}
          </span>
        </div>
      </div>

      {/* Score */}
      <div className={s.scoreCol} style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: '8px' }}>
        {!isLive && (m.period === 'AET' || (hasEt && !hasPen)) && <span style={{fontSize:'0.75rem', fontWeight:'bold', color:'var(--text-muted)'}}>AET</span>}
        {!isLive && (m.period === 'PEN' || hasPen) && <span style={{fontSize:'0.75rem', fontWeight:'900', color:'var(--accent)', background: 'rgba(59, 130, 246, 0.15)', padding: '2px 6px', borderRadius: '4px'}}>PEN</span>}
        
        {isLive ? (
          <span className={s.scoreDisplay}>{hs} <span className={s.liveDot} /> {as}</span>
        ) : (
          <span className={s.scoreDisplay} style={{ display: 'flex', alignItems: 'center' }}>
            {hs}
            {hasPen && <span style={{fontSize:'0.85em', margin:'0 4px', color:'var(--text-muted)'}}>({m.home_score_pen})</span>}
            <span style={{ margin: '0 4px' }}>:</span>
            {hasPen && <span style={{fontSize:'0.85em', margin:'0 4px', color:'var(--text-muted)'}}>({m.away_score_pen})</span>}
            {as}
          </span>
        )}
      </div>
    </div>
  )
}
