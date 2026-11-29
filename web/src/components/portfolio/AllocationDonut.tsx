import { useMemo } from 'react'
import type { PortfolioPosition } from '../../types'
import { faNum } from '../../lib/format'

const PALETTE = ['var(--accent)', 'var(--violet)', 'var(--accent-2)', 'var(--pos)', 'var(--neg)', 'var(--text-2)']

type Slice = { name: string; value: number; fraction: number; start: number; color: string }

function makeSlices(values: Map<string, number>, colors: Map<string, string>): Slice[] {
  const total = [...values.values()].reduce((sum, value) => sum + value, 0) || 1
  let cursor = 0
  return [...values.entries()]
    .filter(([, value]) => value > 0)
    .sort((a, b) => b[1] - a[1])
    .map(([name, value]) => {
      const fraction = value / total
      const start = cursor
      cursor += fraction
      return { name, value, fraction, start, color: colors.get(name) ?? 'var(--text-2)' }
    })
}

function Ring({ slices, title }: { slices: Slice[]; title: string }) {
  const radius = 42
  const circumference = 2 * Math.PI * radius
  return (
    <div className="flex min-w-0 flex-1 flex-col items-center gap-2">
      <div className="relative h-28 w-28 flex-shrink-0">
        <svg className="h-full w-full" viewBox="0 0 112 112" role="img" aria-label={title}>
          <g transform="translate(56, 56) rotate(-90)">
            <circle r={radius} fill="none" stroke="var(--surface-3)" strokeWidth="13" />
            {slices.map((slice) => (
              <circle
                key={slice.name}
                r={radius}
                fill="none"
                stroke={slice.color}
                strokeWidth="13"
                strokeDasharray={`${slice.fraction * circumference} ${circumference}`}
                strokeDashoffset={-slice.start * circumference}
              />
            ))}
          </g>
        </svg>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <b className="font-mono text-base text-[var(--text-1)]">{faNum(slices.length)}</b>
          <span className="text-[8px] text-[var(--text-4)]">دارایی</span>
        </div>
      </div>
      <span className="text-[10px] font-semibold text-[var(--text-2)]">{title}</span>
    </div>
  )
}

export function AllocationDonut({ positions }: { positions: PortfolioPosition[] }) {
  const { actual, target, legend } = useMemo(() => {
    const actualByUnderlying = new Map<string, number>()
    const targetByUnderlying = new Map<string, number>()
    for (const position of positions) {
      const name = position.underlying || 'نامشخص'
      actualByUnderlying.set(name, (actualByUnderlying.get(name) ?? 0) + Math.abs(position.market_value ?? position.cost_basis))
      targetByUnderlying.set(name, (targetByUnderlying.get(name) ?? 0) + (position.target_weight || 0))
    }
    const names = [...new Set([...actualByUnderlying.keys(), ...targetByUnderlying.keys()])]
    const colors = new Map(names.map((name, index) => [name, PALETTE[index % PALETTE.length]]))
    const actualSlices = makeSlices(actualByUnderlying, colors)
    const targetSlices = makeSlices(targetByUnderlying, colors)
    return {
      actual: actualSlices,
      target: targetSlices,
      legend: names.map((name) => ({ name, color: colors.get(name) ?? 'var(--text-2)' })),
    }
  }, [positions])

  if (!actual.length) return null

  return (
    <div className="flex h-full min-h-0 flex-col justify-center gap-3">
      <div className="flex items-center justify-center gap-2 sm:gap-8">
        <Ring slices={actual} title="ترکیب فعلی" />
        <div className="h-20 w-px bg-[var(--border)]" />
        <Ring slices={target} title="ترکیب هدف" />
      </div>
      <div className="flex max-h-14 flex-wrap justify-center gap-x-4 gap-y-1 overflow-y-auto">
        {legend.map((item) => (
          <span key={item.name} className="flex items-center gap-1.5 text-[9px] text-[var(--text-3)]">
            <i className="h-1.5 w-1.5 rounded-full" style={{ background: item.color }} />
            {item.name}
          </span>
        ))}
      </div>
    </div>
  )
}
