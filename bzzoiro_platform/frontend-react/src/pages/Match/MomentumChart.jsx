import { useMemo } from 'react'
import {
  ComposedChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  ReferenceLine
} from 'recharts'
import { Card } from '../../components/Shared'

export default function MomentumChart({ momentumData, homeTeamName, awayTeamName, events = [] }) {
  
  const chartData = useMemo(() => {
    if (!momentumData || !Array.isArray(momentumData)) return []
    
    return momentumData.map((d) => {
      const v = d.v || 0
      return {
        minute: d.m,
        value: Math.max(-100, Math.min(100, v)),
        isHome: v > 0
      }
    })
  }, [momentumData])

  if (!chartData || chartData.length === 0) {
    return (
      <Card>
        <div style={{ padding: 20, textAlign: 'center', color: 'var(--text-muted)' }}>
          No momentum data available for this match.
        </div>
      </Card>
    )
  }

  const HOME_COLOR = 'var(--accent)'
  const AWAY_COLOR = 'var(--red)'

  const goals = events.filter(e => e.type === 'GOAL')

  return (
    <Card>
      <div style={{ padding: '20px' }}>
        <h3 style={{ marginTop: 0, marginBottom: 16 }}>Match Momentum</h3>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16, fontSize: 14 }}>
          <span style={{ color: HOME_COLOR, fontWeight: 600 }}>↑ {homeTeamName} Pressure</span>
          <span style={{ color: AWAY_COLOR, fontWeight: 600 }}>↓ {awayTeamName} Pressure</span>
        </div>
        <div style={{ width: '100%', height: 250 }}>
          <ResponsiveContainer>
            <ComposedChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
              <XAxis 
                dataKey="minute" 
                tick={{ fill: 'var(--text-muted)', fontSize: 12 }} 
                tickLine={false}
                axisLine={{ stroke: 'var(--border)' }}
                minTickGap={20}
              />
              <YAxis 
                domain={[-100, 100]} 
                ticks={[-100, -50, 0, 50, 100]}
                tick={{ fill: 'var(--text-muted)', fontSize: 12 }} 
                tickLine={false}
                axisLine={false}
              />
              <Tooltip 
                cursor={{ fill: 'rgba(255, 255, 255, 0.05)' }}
                content={({ active, payload }) => {
                  if (active && payload && payload.length) {
                    const data = payload[0].payload
                    const isHome = data.value > 0
                    const val = Math.abs(data.value)
                    const team = isHome ? homeTeamName : awayTeamName
                    return (
                      <div style={{
                        background: 'var(--bg-primary)',
                        border: '1px solid var(--border)',
                        padding: '8px 12px',
                        borderRadius: 6,
                        boxShadow: '0 4px 12px rgba(0,0,0,0.5)',
                        fontSize: 13
                      }}>
                        <div style={{ color: 'var(--text-muted)', marginBottom: 4 }}>Minute {data.minute}</div>
                        <div style={{ color: isHome ? HOME_COLOR : AWAY_COLOR, fontWeight: 600 }}>
                          {team} Pressure: {val}%
                        </div>
                      </div>
                    )
                  }
                  return null
                }}
              />
              <ReferenceLine y={0} stroke="var(--border)" />
              {goals.map((g, i) => (
                <ReferenceLine 
                  key={`goal-${i}`} 
                  x={g.minute} 
                  stroke={g.is_home ? HOME_COLOR : AWAY_COLOR} 
                  strokeDasharray="3 3" 
                  label={{ position: g.is_home ? 'insideTop' : 'insideBottom', value: '⚽' }} 
                />
              ))}
              <Bar dataKey="value" radius={[2, 2, 2, 2]}>
                {chartData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.isHome ? HOME_COLOR : AWAY_COLOR} />
                ))}
              </Bar>
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
    </Card>
  )
}
