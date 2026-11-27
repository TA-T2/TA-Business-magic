import { motion } from 'framer-motion'
import { useEffect, useRef, useState } from 'react'
import type { UnderlyingStats } from '../../lib/aggregate'
import { squarify } from '../../lib/treemap'
import { faNum } from '../../lib/format'

interface Props {
  data: UnderlyingStats[]
  onSelect: (underlying: string) => void
}

export function Heatmap({ data, onSelect }: Props) {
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
        return <HeatTile key={t.id} tile={t} stat={stat} idx={idx} onSelect={onSelect} />
      })}
    </div>
  )
}

function HeatTile({
  tile,
  stat,
  idx,
  onSelect,
}: {
  tile: ReturnType<typeof squarify>[number]
  stat: UnderlyingStats
  idx: number
  onSelect: (u: string) => void
}) {
  const ratio = stat.callRatio
  const hue = (ratio - 0.5) * 2 // -1 (all puts) .. 1 (all calls)
  const strength = Math.min(72, 18 + Math.round(Math.abs(hue) * 70))
  const tint = hue >= 0 ? 'var(--call)' : 'var(--put)'
  const bg =
    hue >= 0
      ? `linear-gradient(155deg, color-mix(in srgb, var(--call) ${strength}%, var(--surface-2)), var(--surface-2))`
      : `linear-gradient(155deg, color-mix(in srgb, var(--put) ${strength}%, var(--surface-2)), var(--surface-2))`

  const area = tile.w * tile.h
  const showLabel = area > 1400
  const showCount = area > 2800
  const gap = 3

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ delay: Math.min(idx * 0.012, 0.3), duration: 0.3 }}
      whileHover={{ scale: 1.035, zIndex: 5 }}
      onClick={() => onSelect(stat.underlying)}
      className="group absolute flex cursor-pointer flex-col items-center justify-center overflow-hidden rounded-[6px] border text-center transition-shadow"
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
        <span className="relative z-10 px-1 font-mono text-[11.5px] font-bold text-[var(--text-1)]">{stat.underlying}</span>
      )}
      {showCount && (
        <span className="relative z-10 font-mono text-[9px]" style={{ color: tint }}>
          {faNum(stat.total)} قرارداد · {faNum(ratio * 100, 0)}٪ خرید
        </span>
      )}
    </motion.div>
  )
}
