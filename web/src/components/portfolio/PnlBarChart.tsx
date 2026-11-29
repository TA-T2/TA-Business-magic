import { useEffect, useRef } from 'react'
import type { PortfolioPosition } from '../../types'

function readVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function PnlBarChart({ positions }: { positions: PortfolioPosition[] }) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const draw = () => {
      const dpr = window.devicePixelRatio || 1
      const W = canvas.clientWidth
      const H = canvas.clientHeight
      if (!W || !H) return
      canvas.width = W * dpr
      canvas.height = H * dpr
      const ctx = canvas.getContext('2d')
      if (!ctx) return
      ctx.scale(dpr, dpr)
      ctx.clearRect(0, 0, W, H)

      const pos = readVar('--pos')
      const neg = readVar('--neg')
      const textC = readVar('--text-4')

      const data = positions.map((p) => ({ name: p.name, pnl: p.pnl ?? 0 }))
      if (!data.length) return

      const maxAbs = Math.max(...data.map((d) => Math.abs(d.pnl)), 1)
      const PAD = { t: 24, b: 30, l: 12, r: 12 }
      const CW = W - PAD.l - PAD.r
      const CH = H - PAD.t - PAD.b
      const midY = PAD.t + CH / 2
      const barW = Math.min(36, (CW / data.length) * 0.6)
      const gap = CW / data.length

      ctx.strokeStyle = textC
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(PAD.l, midY)
      ctx.lineTo(W - PAD.r, midY)
      ctx.stroke()

      data.forEach((d, i) => {
        const x = PAD.l + gap * i + gap / 2 - barW / 2
        const h = (Math.abs(d.pnl) / maxAbs) * (CH / 2 - 4)
        const y = d.pnl >= 0 ? midY - h : midY
        ctx.fillStyle = d.pnl >= 0 ? pos : neg
        ctx.fillRect(x, y, barW, h)

        ctx.fillStyle = d.pnl >= 0 ? pos : neg
        ctx.font = '700 9px JetBrains Mono, monospace'
        ctx.textAlign = 'center'
        ctx.textBaseline = d.pnl >= 0 ? 'bottom' : 'top'
        ctx.fillText(new Intl.NumberFormat('fa-IR', { notation: 'compact', maximumFractionDigits: 1 }).format(d.pnl), x + barW / 2, d.pnl >= 0 ? y - 5 : y + h + 5)

        ctx.fillStyle = textC
        ctx.font = '9px Vazirmatn, sans-serif'
        ctx.textAlign = 'center'
        ctx.textBaseline = 'top'
        const label = d.name.length > 8 ? d.name.slice(0, 7) + '…' : d.name
        ctx.fillText(label, x + barW / 2, H - PAD.b + 4)
      })
    }
    draw()
    const observer = new ResizeObserver(draw)
    observer.observe(canvas)
    return () => observer.disconnect()
  }, [positions])

  return <canvas ref={canvasRef} className="h-full w-full" />
}
