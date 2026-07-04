import { Link } from 'react-router-dom'
import { ProxyImage } from '../Shared'
import s from './PitchLineup.module.css'

function parseFormation(fmt) {
  if (!fmt) return []
  return fmt.split('-').map(n => parseInt(n, 10)).filter(n => !isNaN(n))
}

function PlayerDot({ p, accent }) {
  const fallback = (
    <div className={`${s.jersey} ${accent ? s.jerseyAway : ''}`}>
      <span className={s.jerseyNum}>{p.jersey_number ?? '?'}</span>
    </div>
  )

  return (
    <div className={s.playerDot}>
      {p.player_id ? (
        <ProxyImage 
          type="player" 
          id={p.player_id} 
          alt={p.player_name} 
          fallback={fallback}
          style={{width:32, height:32, borderRadius:'50%', objectFit:'cover', border: `2px solid ${accent ? 'var(--text-primary)' : 'var(--accent)'}`, background: 'var(--bg-card)'}}
        />
      ) : fallback}
      {p.player_id
        ? <Link to={`/player/${p.player_id}`} className={s.playerName}>{shortenName(p.player_name)}</Link>
        : <span className={s.playerName}>{shortenName(p.player_name)}</span>
      }
    </div>
  )
}

function shortenName(name = '') {
  if (!name) return '?'
  const parts = name.split(' ')
  if (parts.length <= 1) return name
  return parts[0][0] + '. ' + parts[parts.length - 1]
}

function FormationRows({ players, formation, isAwayTeam }) {
  const rows = parseFormation(formation)
  const starters = players.filter(p => p.is_starter).slice(0, 11)

  if (!starters.length) return null

  const sorted = [...starters].sort((a, b) => {
    const posOrder = { G: 0, D: 1, M: 2, F: 3 }
    const pa = posOrder[(a.position || '')[0]?.toUpperCase()] ?? 9
    const pb = posOrder[(b.position || '')[0]?.toUpperCase()] ?? 9
    return pa - pb || (a.jersey_number ?? 99) - (b.jersey_number ?? 99)
  })

  let actualRows = rows;
  if (actualRows.length === 0 && starters.length > 1) {
    actualRows = [4, 4, 2]; // Fallback if no formation string is present
  }

  const gk = sorted.slice(0, 1)
  let idx = 1
  const fieldRows = actualRows.map(count => {
    const row = sorted.slice(idx, idx + count)
    idx += count
    return row
  }).filter(r => r.length > 0)

  if (idx < sorted.length) {
    fieldRows.push(sorted.slice(idx));
  }

  let displayRows
  if (isAwayTeam) {
    displayRows = [gk, ...fieldRows]
  } else {
    displayRows = [...[...fieldRows].reverse(), gk]
  }

  return (
    <div className={s.formationRows}>
      {displayRows.map((row, ri) => (
        <div key={ri} className={s.formationRow}>
          {row.map((p, pi) => (
            <PlayerDot key={p.player_id ?? pi} p={p} accent={isAwayTeam} />
          ))}
        </div>
      ))}
    </div>
  )
}

export default function PitchLineup({ homeLineup, awayLineup, homeFormation, awayFormation, homeTeam, awayTeam, homeTeamId, awayTeamId }) {
  return (
    <div className={s.pitchWrap}>
      {/* Formation labels */}
      <div className={s.formationLabels}>
        <span className={s.fmtLabel}>{homeTeam} <em>{homeFormation}</em></span>
        <span className={s.fmtLabel}><em>{awayFormation}</em> {awayTeam}</span>
      </div>

      <div className={s.pitch}>
        {/* Field markings */}
        <div className={s.markings}>
          <div className={s.centerLine} />
          <div className={s.centerCircle} />
          <div className={s.penaltyTop} />
          <div className={s.penaltyBottom} />
          <div className={s.goalTop} />
          <div className={s.goalBottom} />
        </div>

        {/* Away team (top half) — GK at top */}
        <div className={s.half}>
          <FormationRows
            players={awayLineup}
            formation={awayFormation}
            isAwayTeam={true}
          />
        </div>

        {/* Home team (bottom half) — GK at bottom */}
        <div className={s.half}>
          <FormationRows
            players={homeLineup}
            formation={homeFormation}
            isAwayTeam={false}
          />
        </div>
      </div>
    </div>
  )
}
