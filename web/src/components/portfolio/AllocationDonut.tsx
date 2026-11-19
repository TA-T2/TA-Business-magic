import { useMemo } from 'react'
import type { PortfolioPosition } from '../../types'
import { faNum } from '../../lib/format'

const PALETTE = ['var(--accent)', 'var(--violet)', 'var(--accent-2)', 'var(--pos)', 'var(--neg)', 'var(--text-2)']

export function AllocationDonut({ positions }: { positions: PortfolioPosition[] }) {
  const slices = useMemo(() => {
    const byUnderlying = new Map<string, number>()
    for (const p of positions) {
      const cost = Math.abs(p.entry_price * p.quantity)
      byUnderlying.set(p.underlying || '—', (byUnderlying.get(p.underlying || '—') || 0) + cost)
    }
    const total = [...byUnderlying.values()].reduce((a, b) => a + b, 0) || 1
    let cursor = 0
    return [...byUnderlying.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([name, value], i) => {
        const fraction = value / total
        const start = cursor
        cursor += fraction
        return { name, value, fraction, start, color: PALETTE[i % PALETTE.length] }
      })
  }, [positions])

  if (!slices.length) return null

  const R = 40
  const C = 2 * Math.PI * R
  const SIZE = 110

  return (
    <div className="flex h-full items-center gap-4">
      <svg width={SIZE} height={SIZE} viewBox={`0 0 ${SIZE} ${SIZE}`} className="flex-shrink-0">
        <g transform={`translate(${SIZE / 2}, ${SIZE / 2}) rotate(-90)`}>
          <circle r={R} fill="none" stroke="var(--surface-3)" strokeWidth="14" />
          {slices.map((s) => (
            <circle
              key={s.name}
              r={R}
              fill="none"
              stroke={s.color}
              strokeWidth="14"
              strokeDasharray={`${s.fraction * C} ${C}`}
              strokeDashoffset={-s.start * C}
              strokeLinecap="butt"
            />
          ))}
        </g>
      </svg>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5 overflow-y-auto">
        {slices.map((s) => (
          <div key={s.name} className="flex items-center gap-2 text-[11px]">
            <span className="h-2 w-2 flex-shrink-0 rounded-full" style={{ background: s.color }} />
            <span className="truncate text-[var(--text-2)]">{s.name}</span>
            <span className="mr-auto flex-shrink-0 font-mono text-[var(--text-4)]">{faNum(s.fraction * 100, 0)}٪</span>
          </div>
        ))}
      </div>
    </div>
  )
}
