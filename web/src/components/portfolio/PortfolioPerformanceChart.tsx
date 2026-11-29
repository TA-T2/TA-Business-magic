import { useMemo } from 'react'
import { faNum, faPercent } from '../../lib/format'
import type { PortfolioResponse } from '../../types'

export function PortfolioPerformanceChart({ points }: { points: PortfolioResponse['performance']['points'] }) {
  const chart = useMemo(() => {
    if (points.length < 2) return null
    const width = 900
    const height = 220
    const pad = 28
    const values = points.map((point) => point.pnl)
    const min = Math.min(...values, 0)
    const max = Math.max(...values, 0)
    const span = max - min || 1
    const x = (index: number) => pad + index / (points.length - 1) * (width - pad * 2)
    const y = (value: number) => pad + (max - value) / span * (height - pad * 2)
    const line = points.map((point, index) => `${index ? 'L' : 'M'}${x(index)},${y(point.pnl)}`).join(' ')
    const area = `${line} L${x(points.length - 1)},${height - pad} L${x(0)},${height - pad} Z`
    return { width, height, line, area, zero: y(0), min, max }
  }, [points])

  if (!chart) return <div className="flex h-full items-center justify-center text-[11px] text-[var(--text-4)]">برای رسم روند این بازه، دست‌کم دو روز داده لازم است.</div>
  const latest = points.at(-1)!
  return <div className="flex h-full min-h-0 flex-col">
    <div className="mb-2 flex items-center justify-between gap-3 px-1"><span className="text-[10px] text-[var(--text-4)]">آخرین سود و زیان ثبت‌شده</span><b className="font-mono text-xs" style={{color: latest.pnl >= 0 ? 'var(--pos)' : 'var(--neg)'}}>{faNum(latest.pnl)} ریال · {faPercent(latest.return_pct, 1, true)}</b></div>
    <svg viewBox={`0 0 ${chart.width} ${chart.height}`} preserveAspectRatio="none" className="min-h-0 flex-1 overflow-visible" role="img" aria-label="روند سود و زیان پورتفولیو">
      <defs><linearGradient id="portfolioArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="var(--accent)" stopOpacity=".32"/><stop offset="1" stopColor="var(--accent)" stopOpacity=".02"/></linearGradient></defs>
      <line x1="28" x2="872" y1={chart.zero} y2={chart.zero} stroke="var(--border)" strokeDasharray="5 6" />
      <path d={chart.area} fill="url(#portfolioArea)" />
      <path d={chart.line} fill="none" stroke="var(--accent)" strokeWidth="3" vectorEffect="non-scaling-stroke" />
    </svg>
    <div className="mt-1 flex justify-between px-1 text-[9px] text-[var(--text-4)]"><span>{new Date(points[0].date).toLocaleDateString('fa-IR')}</span><span>{new Date(latest.date).toLocaleDateString('fa-IR')}</span></div>
  </div>
}
