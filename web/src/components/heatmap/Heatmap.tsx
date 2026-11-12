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
  const hue = ratio * 2 - 1 // -1 (all puts) .. 1 (all calls)
  const bg =
    hue >= 0
      ? `color-mix(in srgb, var(--call) ${Math.round(hue * 55)}%, var(--surface-2))`
      : `color-mix(in srgb, var(--put) ${Math.round(-hue * 55)}%, var(--surface-2))`

  const area = tile.w * tile.h
  const showLabel = area > 1400
  const showCount = area > 2800

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ delay: Math.min(idx * 0.012, 0.3), duration: 0.3 }}
      whileHover={{ scale: 1.03, zIndex: 5 }}
      onClick={() => onSelect(stat.underlying)}
      className="absolute flex cursor-pointer flex-col items-center justify-center overflow-hidden rounded-[3px] border border-[var(--bg)] text-center transition-shadow hover:shadow-[0_0_0_1px_var(--border-strong),0_8px_24px_-8px_rgba(0,0,0,0.5)]"
      style={{
        left: tile.x,
        top: tile.y,
        width: Math.max(0, tile.w - 2),
        height: Math.max(0, tile.h - 2),
        background: bg,
      }}
    >
      {showLabel && (
        <span className="px-1 font-mono text-[11px] font-semibold text-[var(--text-1)] drop-shadow-sm">
          {stat.underlying}
        </span>
      )}
      {showCount && <span className="font-mono text-[9px] text-[var(--text-2)]">{faNum(stat.total)} قرارداد</span>}
    </motion.div>
  )
}
