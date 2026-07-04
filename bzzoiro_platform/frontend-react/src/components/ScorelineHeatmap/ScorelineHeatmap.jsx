import s from './ScorelineHeatmap.module.css'

/**
 * ScorelineHeatmap
 * Renders a 6x6 Poisson scoreline probability grid.
 *
 * Props:
 *   scoreGrid  – object { "0-0": 4.5, "1-0": 10.2, ... }
 *   homeTeam   – string
 *   awayTeam   – string
 *   xgHome     – number (optional, display only)
 *   xgAway     – number (optional, display only)
 */
export default function ScorelineHeatmap({ scoreGrid, homeTeam, awayTeam, xgHome, xgAway }) {
  if (!scoreGrid || Object.keys(scoreGrid).length === 0) return null

  const MAX_GOALS = 5  // 0..5 (5 means "5+")
  const labels = ['0', '1', '2', '3', '4', '5+']

  const allVals = Object.values(scoreGrid).map(Number)
  const maxProb = Math.max(...allVals)

  function getCell(h, a) {
    const key = `${h}-${a}`
    return Number(scoreGrid[key] || 0)
  }

  function getColor(prob) {
    if (prob === 0) return 'transparent'
    const intensity = Math.min(prob / maxProb, 1)
    const lightness = Math.round(70 - intensity * 55)   // 70% (light) to 15% (dark)
    const alpha = 0.15 + intensity * 0.85
    return `hsla(171, 75%, ${lightness}%, ${alpha.toFixed(2)})`
  }

  let bestKey = '', bestProb = 0
  for (const [k, v] of Object.entries(scoreGrid)) {
    if (v > bestProb) { bestProb = v; bestKey = k }
  }

  return (
    <div className={s.wrap}>
      <div className={s.header}>
        <span className={s.title}>⚽ Scoreline Probabilities</span>
        {xgHome != null && xgAway != null && (
          <span className={s.xgHint}>
            AI xG: <strong>{Number(xgHome).toFixed(2)}</strong> – <strong>{Number(xgAway).toFixed(2)}</strong>
          </span>
        )}
      </div>

      <div className={s.tableWrap}>
        <table className={s.table}>
          <thead>
            <tr>
              {/* top-left corner cell */}
              <th className={s.cornerCell}>
                <span className={s.axisLabelH}>{homeTeam || 'Home'} →</span>
                <span className={s.axisLabelA}>↓ {awayTeam || 'Away'}</span>
              </th>
              {labels.map(l => (
                <th key={l} className={s.colHeader}>{l}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map((rowLabel, a) => (
              <tr key={a}>
                <td className={s.rowHeader}>{rowLabel}</td>
                {labels.map((colLabel, h) => {
                  const prob = getCell(h, a)
                  const isBest = `${h}-${a}` === bestKey
                  return (
                    <td
                      key={h}
                      className={`${s.cell} ${isBest ? s.cellBest : ''}`}
                      style={{ background: getColor(prob) }}
                      title={`${homeTeam || 'Home'} ${h} – ${awayTeam || 'Away'} ${a}: ${prob.toFixed(1)}%`}
                    >
                      {prob >= 1 ? `${prob.toFixed(1)}%` : (prob > 0 ? `${prob.toFixed(1)}%` : '')}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className={s.footer}>
        Most likely: <strong>{bestKey.replace('-', ' – ')}</strong> ({bestProb.toFixed(1)}%)
        &nbsp;·&nbsp; Darker = more likely
      </div>
    </div>
  )
}
