import { useState } from 'react'
import s from './Shared.module.css'

export function ProxyImage({ type, id, alt = '', className, style, fallback }) {
  const [error, setError] = useState(false)

  if (error || !id) {
    return fallback || null
  }

  let src = `https://sports.bzzoiro.com/img/${type}/${id}/?bg=transparent`
  if (type === 'player') {
    src += '&sor=true'
  }

  return (
    <img
      src={src}
      alt={alt}
      className={className}
      style={style}
      onError={() => setError(true)}
    />
  )
}
export function Spinner() {
  return <div className={s.spinnerWrap}><div className={s.spinner} /></div>
}

export function EmptyState({ emoji = '📭', title = 'Nothing here yet', text = '' }) {
  return (
    <div className={s.empty}>
      <div className={s.emptyEmoji}>{emoji}</div>
      <h3 className={s.emptyTitle}>{title}</h3>
      {text && <p className={s.emptyText}>{text}</p>}
    </div>
  )
}

export function Card({ children, style }) {
  return <div className={s.card} style={style}>{children}</div>
}

export function CardHeader({ children }) {
  return <div className={s.cardHeader}>{children}</div>
}

export function Badge({ children, variant = 'default' }) {
  return <span className={`${s.badge} ${s[`badge_${variant}`] || ''}`}>{children}</span>
}

export function FormBadge({ result, match }) {
  const cls = { W: s.formW, D: s.formD, L: s.formL }[result] || ''
  const label = { W: 'Win', D: 'Draw', L: 'Loss' }[result] || result
  
  if (!match) {
    return <span className={`${s.formBadge} ${cls}`} title={label}>{result}</span>
  }

  return (
    <div className={s.formBadgeWrap}>
      <span className={`${s.formBadge} ${cls}`}>{result}</span>
      <div className={s.formTooltip}>
        <div className={s.tooltipDate}>{new Date(match.event_date).toLocaleDateString(undefined, {month: 'short', day: 'numeric', year: 'numeric'})}</div>
        <div>
          <span>{match.home_team}</span>
          <span className={s.tooltipScore}>{match.home_score} - {match.away_score}</span>
          <span>{match.away_team}</span>
        </div>
      </div>
    </div>
  )
}

export function Tabs({ tabs, active, onSelect }) {
  return (
    <div className={s.tabs}>
      {tabs.map(t => (
        <button
          key={t.id}
          className={`${s.tab} ${active === t.id ? s.tabActive : ''} ${t.disabled ? s.tabDisabled : ''}`}
          onClick={() => !t.disabled && onSelect(t.id)}
          disabled={t.disabled}
        >
          {t.label}
        </button>
      ))}
    </div>
  )
}
