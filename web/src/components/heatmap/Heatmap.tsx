import { motion } from 'framer-motion'
import { useEffect, useRef, useState } from 'react'
import type { UnderlyingStats } from '../../lib/aggregate'
import { squarify } from '../../lib/treemap'
import { faNum } from '../../lib/format'

interface Props {
  data: UnderlyingStats[]
  changes: Map<string, number>
  onSelect: (underlying: string) => void
}

export function Heatmap({ data, changes, onSelect }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ w: 800, h: 480 })

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const obs = new ResizeObserver((entries) => {
      const r = entries[0].contentRect
      setSize({ w: r.width, h: r.height })
    })
    obs.observe(el)
    return () => obs.disconnect()
  }, [])

  const top = data.slice(0, 40)
  const tiles = squarify(
    top.map((d) => ({ id: d.underlying, value: d.total })),
    0,
    0,
    size.w,
    size.h,
  )

  return (
    <div ref={ref} className="relative h-full w-full">
      {tiles.map((t, idx) => {
        const stat = top.find((d) => d.underlying === t.id)!
        return <HeatTile key={t.id} tile={t} stat={stat} change={changes.get(normalizeSymbol(stat.underlying))} idx={idx} onSelect={onSelect} />
      })}
    </div>
  )
}

function HeatTile({
  tile,
  stat,
  change,
  idx,
  onSelect,
}: {
  tile: ReturnType<typeof squarify>[number]
  stat: UnderlyingStats
  change?: number
  idx: number
  onSelect: (u: string) => void
}) {
  const ratio = stat.callRatio
  const hasPrice = change != null && Number.isFinite(change)
  const magnitude = hasPrice ? Math.min(1, Math.abs(change) / 5) : 0
  const strength = Math.round(30 + magnitude * 58)
  const isFlat = hasPrice && Math.abs(change) < 0.01
  const tint = !hasPrice || isFlat ? 'var(--text-3)' : change > 0 ? 'var(--pos)' : 'var(--neg)'
  const bg = !hasPrice || isFlat
    ? 'linear-gradient(155deg, var(--surface-3), var(--surface-2))'
    : `linear-gradient(155deg, color-mix(in srgb, ${tint} ${strength}%, #15181b), color-mix(in srgb, ${tint} ${Math.max(22, strength - 20)}%, #111315))`

  const area = tile.w * tile.h
  const showLabel = area > 1400
  const showCount = area > 2800
  const gap = 3

  return (
    <motion.button
      type="button"
      data-heatmap-tile={stat.underlying}
      aria-label={`${stat.underlying}، ${hasPrice ? isFlat ? 'بدون تغییر' : `${change! > 0 ? 'رشد' : 'افت'} ${faNum(Math.abs(change!), 1)} درصد` : 'بدون قیمت روز'}، ${faNum(stat.total)} قرارداد`}
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ delay: Math.min(idx * 0.012, 0.3), duration: 0.3 }}
      whileHover={{ scale: 1.035, zIndex: 5 }}
      onClick={() => onSelect(stat.underlying)}
      className="group absolute flex cursor-pointer flex-col items-center justify-center overflow-hidden rounded-[5px] border text-center transition-shadow focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--accent)]"
      style={{
        left: tile.x + gap / 2,
        top: tile.y + gap / 2,
        width: Math.max(0, tile.w - gap),
        height: Math.max(0, tile.h - gap),
        background: bg,
        borderColor: 'color-mix(in srgb, var(--border) 60%, transparent)',
      }}
    >
      <div
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-200 group-hover:opacity-100"
        style={{ boxShadow: `inset 0 0 0 1px ${tint}, 0 8px 24px -10px rgba(0,0,0,0.6)` }}
      />
      {showLabel && (
        <span className="relative z-10 px-1 font-mono text-[12px] font-black text-white">{stat.underlying}</span>
      )}
      {showCount && (
        <><strong className="relative z-10 mt-1 font-mono text-[11px] text-white">{hasPrice ? `${change! >= 0 ? '+' : ''}${faNum(change!, 1)}٪` : 'بدون قیمت روز'}</strong><span className="relative z-10 mt-1 font-mono text-[8px] text-white/70">{faNum(stat.total)} قرارداد · {faNum(ratio * 100, 0)}٪ خرید</span></>
      )}
    </motion.button>
  )
}

function normalizeSymbol(value: string) {
  return value.replaceAll('ي', 'ی').replaceAll('ك', 'ک').replace(/\s+/g, '').toLowerCase()
}
