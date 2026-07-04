import React, { useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import s from './KnockoutBracket.module.css';

const STAGE_ORDER = [
  'Round 1',
  'Round 2',
  'Round 3',
  'Round 4',
  'Round 5',
  'Round of 64',
  'Round of 32',
  'Round of 16',
  'Quarterfinals',
  'Semifinals',
  'Final',
  'Play-offs',
];

export default function KnockoutBracket({ matches }) {
  const nav = useNavigate();

  const brackets = useMemo(() => {
    const bracketGroups = {}; // e.g. "Main": [matches...], "Qualification": [matches...]
    
    matches.forEach(m => {
      const rn = m.round_name;
      if (!rn) return;
      
      const rnLower = rn.toLowerCase();
      if (!rnLower.includes('final') && !rnLower.includes('semi') && 
          !rnLower.includes('quarter') && !rnLower.includes('round of') && 
          !rnLower.includes('play-off') && !rnLower.includes('playoff') &&
          !rnLower.includes('qualification')) {
        return;
      }
      
      let bracketName = 'Main Tournament';
      if (rnLower.includes('qualification')) bracketName = 'Qualification Bracket';
      else if (rnLower.includes('promotion')) bracketName = 'Promotion Play-offs';
      else if (rnLower.includes('relegation')) bracketName = 'Relegation Play-offs';
      else if (rnLower.includes('play-off') || rnLower.includes('playoff')) bracketName = 'Play-offs Bracket';
      
      let stageName = rn;
      if (rnLower.includes('final') && !rnLower.includes('semi') && !rnLower.includes('quarter')) stageName = 'Final';
      else if (rnLower.includes('semi')) stageName = 'Semifinals';
      else if (rnLower.includes('quarter')) stageName = 'Quarterfinals';
      else if (rnLower.includes('round of 16')) stageName = 'Round of 16';
      else if (rnLower.includes('round of 32')) stageName = 'Round of 32';
      else if (rnLower.includes('round of 64')) stageName = 'Round of 64';
      
      if (!bracketGroups[bracketName]) bracketGroups[bracketName] = [];
      bracketGroups[bracketName].push({ ...m, parsedStage: stageName });
    });

    const parsedBrackets = [];
    
    Object.keys(bracketGroups).forEach(bName => {
      const bMatches = bracketGroups[bName];
      const byStage = {};
      bMatches.forEach(m => {
        if (!byStage[m.parsedStage]) byStage[m.parsedStage] = [];
        byStage[m.parsedStage].push(m);
      });
      
      const matchupsByStage = {};
      Object.keys(byStage).forEach(st => {
        const matchups = {};
        byStage[st].forEach(m => {
          const t1 = m.home_team_id;
          const t2 = m.away_team_id;
          if (!t1 || !t2) return;
          const key = [t1, t2].sort().join('_');
          if (!matchups[key]) {
            matchups[key] = {
              id: key,
              team1: { id: m.home_team_id, name: m.home_team },
              team2: { id: m.away_team_id, name: m.away_team },
              matches: []
            };
          }
          matchups[key].matches.push(m);
        });
        matchupsByStage[st] = Object.values(matchups);
      });
      
      const stagesPresent = STAGE_ORDER.filter(st => matchupsByStage[st] && matchupsByStage[st].length > 0);
      if (stagesPresent.length === 0) {
        const remainingStages = Object.keys(matchupsByStage).filter(s => !STAGE_ORDER.includes(s));
        remainingStages.forEach(st => stagesPresent.push(st));
        if (stagesPresent.length === 0) return;
      }
      
      const finalMatchups = matchupsByStage['Final'] || [];
      const hasFinal = finalMatchups.length > 0;
      
      const treeCols = stagesPresent.map(st => ({ 
        title: st, 
        matchups: matchupsByStage[st] || [] 
      }));
      
      parsedBrackets.push({ name: bName, tree: treeCols, stages: stagesPresent });
    });
    
    parsedBrackets.sort((a, b) => {
      if (a.name === 'Main Tournament') return -1;
      if (b.name === 'Main Tournament') return 1;
      return a.name.localeCompare(b.name);
    });
    
    return parsedBrackets;
  }, [matches]);

  if (brackets.length === 0) {
    return (
      <div className={s.empty}>
        <div className={s.emptyIcon}>⚔️</div>
        <h3>No Knockout Data</h3>
        <p>There are no knockout stage matches available for this season.</p>
      </div>
    );
  }

  const renderMatchup = (mu) => {
    if (!mu) return <div className={s.matchupEmpty}>TBD</div>;

    let t1Score = 0;
    let t2Score = 0;
    let isFinished = true;
    let hasExtraTime = false;
    let hasPenalties = false;

    let t1Pen = null;
    let t2Pen = null;

    mu.matches.forEach(m => {
      if (m.status !== 'finished') isFinished = false;
      const isAetOrPen = m.period === 'AET' || m.period === 'PEN' || m.period === 'aet' || m.period === 'penalties';
      if (isAetOrPen || m.home_score_et != null) hasExtraTime = true;
      if (m.period === 'PEN' || m.period === 'penalties' || m.home_score_pen != null) hasPenalties = true;
      
      let hs = parseInt(m.home_score || 0, 10);
      let as = parseInt(m.away_score || 0, 10);
      let hsEt = parseInt(m.home_score_et || 0, 10);
      let asEt = parseInt(m.away_score_et || 0, 10);
      
      if (isAetOrPen) {
        hs = hs + (isNaN(hsEt) ? 0 : hsEt);
        as = as + (isNaN(asEt) ? 0 : asEt);
      }
      
      if (m.home_team_id === mu.team1.id) {
        t1Score += hs;
        t2Score += as;
        if (m.home_score_pen != null) t1Pen = m.home_score_pen;
        if (m.away_score_pen != null) t2Pen = m.away_score_pen;
      } else {
        t1Score += as;
        t2Score += hs;
        if (m.away_score_pen != null) t1Pen = m.away_score_pen;
        if (m.home_score_pen != null) t2Pen = m.home_score_pen;
      }
    });

    let t1Winner = isFinished && t1Score > t2Score;
    let t2Winner = isFinished && t2Score > t1Score;
    if (hasPenalties && t1Pen != null && t2Pen != null) {
      t1Winner = parseInt(t1Pen, 10) > parseInt(t2Pen, 10);
      t2Winner = parseInt(t2Pen, 10) > parseInt(t1Pen, 10);
    }
    const isDraw   = isFinished && t1Score === t2Score;

    let suffix = null;
    if (isFinished) {
      if (hasPenalties)  suffix = <span className={s.suffixBadge}>PEN</span>;
      else if (hasExtraTime) suffix = <span className={s.suffixBadge}>AET</span>;
    }

    const firstMatch = mu.matches[0];

    return (
      <div className={s.matchupCard} onClick={() => firstMatch ? nav(`/match/${firstMatch.id}`) : null} style={{ cursor: firstMatch ? 'pointer' : 'default' }}>
        <div className={`${s.teamRow} ${t1Winner ? s.winner : ''}`}>
          <span className={s.teamName}>{mu.team1.name}</span>
          <span className={s.score}>
            {isFinished ? t1Score : '-'}
            {hasPenalties && t1Pen != null && <span style={{fontSize:'0.8em', marginLeft:'4px', color:'var(--text-muted)', fontWeight:'normal'}}>({t1Pen})</span>}
          </span>
        </div>
        <div className={`${s.teamRow} ${t2Winner ? s.winner : ''}`}>
          <span className={s.teamName}>{mu.team2.name}</span>
          <span className={s.score}>
            {isFinished ? t2Score : '-'}
            {hasPenalties && t2Pen != null && <span style={{fontSize:'0.8em', marginLeft:'4px', color:'var(--text-muted)', fontWeight:'normal'}}>({t2Pen})</span>}
          </span>
        </div>
        {suffix && <div className={s.suffixRow}>{suffix}</div>}
        {isDraw && !hasPenalties && !hasExtraTime && isFinished && (
          <div className={s.suffixRow}><span className={s.suffixBadge} style={{background:'hsl(224,16%,30%)'}}>DRAW</span></div>
        )}
      </div>
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}>
      {brackets.map(bracket => (
        <div key={bracket.name} className={s.bracketContainer}>
          <h2 style={{ padding: '16px', margin: 0, borderBottom: '1px solid var(--bg-primary)', background: 'var(--bg-card)', borderRadius: '8px 8px 0 0', fontSize: '1.1rem' }}>
            {bracket.name}
          </h2>
          <div className={s.bracketScroll} style={{ borderTopLeftRadius: 0, borderTopRightRadius: 0 }}>
            {bracket.tree.map((col, idx) => (
              <div key={col.title} className={s.column}>
                <h3 className={s.columnTitle}>{col.title}</h3>
                <div className={s.matchupsWrap}>
                  {col.matchups.map((mu, i) => (
                    <div key={mu ? mu.id : `empty-${i}`} className={s.matchupWrapper}>
                      {renderMatchup(mu)}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
