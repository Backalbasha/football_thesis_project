import { useEffect, useRef, useState } from 'react'
import s from './Match.module.css'

const COLORS = {
  goal:  { fill: 'rgba(34,197,94,0.85)',  stroke: '#16a34a' },
  save:  { fill: 'rgba(59,130,246,0.75)',  stroke: '#2563eb' },
  miss:  { fill: 'rgba(249,115,22,0.70)',  stroke: '#ea580c' },
  block: { fill: 'rgba(100,116,139,0.70)', stroke: '#475569' },
  _:     { fill: 'rgba(148,163,184,0.60)', stroke: '#64748b' },
}

export default function ShotmapCanvas({ shots, homeName, awayName }) {
  const canvasRef  = useRef(null)
  const [tooltip, setTooltip] = useState({ visible: false, x: 0, y: 0, shot: null })
  const shotDataRef = useRef([])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    const W = canvas.width, H = canvas.height
    shotDataRef.current = []

    ctx.fillStyle = '#1a4731'
    ctx.fillRect(0, 0, W, H)
    for (let i = 0; i < 10; i++) {
      if (i % 2 === 0) { ctx.fillStyle = '#1e5238'; ctx.fillRect(i * W/10, 0, W/10, H) }
    }

    const lc = 'rgba(255,255,255,0.65)'
    ctx.strokeStyle = lc; ctx.lineWidth = 1.5

    ctx.strokeRect(30, 20, W-60, H-40)
    ctx.beginPath(); ctx.moveTo(W/2, 20); ctx.lineTo(W/2, H-20); ctx.stroke()
    ctx.beginPath(); ctx.arc(W/2, H/2, 60, 0, Math.PI*2); ctx.stroke()
    ctx.fillStyle = lc; ctx.beginPath(); ctx.arc(W/2, H/2, 3, 0, Math.PI*2); ctx.fill()

    const pbW = (W-60)*0.18, pbH = (H-40)*0.6
    const pbTop = H/2 - pbH/2
    const sbW = pbW*0.45, sbH = pbH*0.42
    ctx.strokeStyle = lc; ctx.lineWidth = 1.5

    ctx.strokeRect(30, pbTop, pbW, pbH)
    ctx.strokeRect(30, H/2-sbH/2, sbW, sbH)
    ctx.fillStyle = lc; ctx.beginPath(); ctx.arc(30+pbW*0.65, H/2, 3, 0, Math.PI*2); ctx.fill()
    ctx.beginPath(); ctx.arc(30+pbW*0.65, H/2, 45, -Math.PI*0.35, Math.PI*0.35); ctx.stroke()

    ctx.strokeRect(W-30-pbW, pbTop, pbW, pbH)
    ctx.strokeRect(W-30-sbW, H/2-sbH/2, sbW, sbH)
    ctx.fillStyle = lc; ctx.beginPath(); ctx.arc(W-30-pbW*0.65, H/2, 3, 0, Math.PI*2); ctx.fill()
    ctx.beginPath(); ctx.arc(W-30-pbW*0.65, H/2, 45, Math.PI*0.65, Math.PI*1.35); ctx.stroke()

    const goalH = (H-40)*0.1
    ctx.strokeStyle = 'rgba(255,255,255,0.9)'; ctx.lineWidth = 3
    ctx.strokeRect(22, H/2-goalH/2, 8, goalH)
    ctx.strokeRect(W-30, H/2-goalH/2, 8, goalH)

    shots.forEach(sh => {
      const rawX = parseFloat(sh.pos_x || 50)
      const rawY = parseFloat(sh.pos_y || 50)
      let cx, cy
      if (sh.is_home) {
        cx = 30 + (rawX/100)*(W-60)
        cy = 20 + (rawY/100)*(H-40)
      } else {
        cx = 30 + ((100-rawX)/100)*(W-60)
        cy = 20 + (rawY/100)*(H-40)
      }
      const xg = parseFloat(sh.xg || 0)
      const r  = Math.max(5, Math.min(14, 5 + xg*40))
      const col = COLORS[sh.shot_type] || COLORS._

      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI*2)
      ctx.fillStyle = col.fill; ctx.fill()
      ctx.strokeStyle = col.stroke; ctx.lineWidth = 1.5; ctx.stroke()

      if (sh.shot_type === 'goal') {
        ctx.beginPath(); ctx.arc(cx, cy, r+3, 0, Math.PI*2)
        ctx.strokeStyle = 'rgba(34,197,94,0.4)'; ctx.lineWidth = 2; ctx.stroke()
      }
      shotDataRef.current.push({ cx, cy, r, sh })
    })
  }, [shots])

  function onMouseMove(e) {
    const canvas = canvasRef.current
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect()
    const scaleX = canvas.width / rect.width
    const scaleY = canvas.height / rect.height
    
    const mx = e.nativeEvent.offsetX * scaleX
    const my = e.nativeEvent.offsetY * scaleY

    const found = shotDataRef.current.find(sd => {
      const dist = Math.sqrt(Math.pow(mx - sd.cx, 2) + Math.pow(my - sd.cy, 2));
      return dist <= sd.r + 6;
    })
    
    if (found) {
      setTooltip({ visible: true, x: e.nativeEvent.offsetX + 15, y: e.nativeEvent.offsetY - 25, shot: found.sh })
    } else {
      setTooltip(t => ({ ...t, visible: false }))
    }
  }

  const sh = tooltip.shot
  return (
    <div className={s.shotmapWrap}>
      <div className={s.shotmapTeamRow}>
        <span className={s.shotmapLabel}>{homeName || 'Home'}</span>
        <span className={s.shotmapLabel}>{awayName || 'Away'}</span>
      </div>
      <canvas
        ref={canvasRef}
        width={620} height={420}
        className={s.canvas}
        onMouseMove={onMouseMove}
        onMouseLeave={() => setTooltip(t => ({ ...t, visible: false }))}
      />
      <div className={s.shotmapLegend}>
        {[['goal','#22c55e','Goal'],['save','#3b82f6','Saved'],['miss','#f97316','Off Target'],['block','#64748b','Blocked']].map(([key, col, label]) => (
          <span key={key} className={s.legendItem}>
            <span className={s.legendDot} style={{background:col}} />
            {label}
          </span>
        ))}
      </div>
      <div className={s.shotmapHint}>Circle size = xG value • Hover for details</div>

      {tooltip.visible && sh && (
        <div className={s.shotTooltip} style={{ left: `${tooltip.x}px`, top: `${tooltip.y}px` }}>
          <div className={s.ttName}>{sh.player_name || 'Unknown'}</div>
          <div className={s.ttTeam}>{sh.team_name || ''} · {sh.minute || 0}'</div>
          <div className={s.ttGrid}>
            <span>Outcome</span><span style={{textTransform:'capitalize',fontWeight:600}}>{sh.shot_type || '–'}</span>
            <span>Body part</span><span>{sh.body_part || '–'}</span>
            <span>xG</span><span style={{color:'var(--accent)',fontWeight:700}}>{sh.xg ? parseFloat(sh.xg).toFixed(3) : '–'}</span>
            <span>xGOT</span><span>{sh.xgot ? parseFloat(sh.xgot).toFixed(3) : '–'}</span>
          </div>
        </div>
      )}
    </div>
  )
}
