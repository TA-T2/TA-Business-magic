import { useEffect, useRef, useState } from 'react'
import { faNum } from '../../lib/format'

function readVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

interface Props {
  spot: number
  strike: number
  premium: number
  contractType: 'call' | 'put' | string
  lotSize: number
}

// A profit/loss-at-expiry curve vs underlying price. This is a plain
// function plot (x = price, not time), so a canvas draw is a better fit
// here than the time-series chart library used elsewhere in the app.
export function PayoffDiagram({ spot, strike, premium, contractType, lotSize }: Props) {
  const [side, setSide] = useState<'long' | 'short'>('long')
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || spot <= 0 || strike <= 0) return
    const dpr = window.devicePixelRatio || 1
    const W = canvas.clientWidth
    const H = canvas.clientHeight
    if (!W || !H) return
    canvas.width = W * dpr
    canvas.height = H * dpr
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.scale(dpr, dpr)

    const bg = readVar('--bg')
    const grid = readVar('--border')
    const textC = readVar('--text-4')
    const pos = readVar('--pos')
    const neg = readVar('--neg')
    const accent = readVar('--accent')

    ctx.fillStyle = bg
    ctx.fillRect(0, 0, W, H)

    const isCall = contractType === 'call'
    const dir = side === 'long' ? 1 : -1
    const low = spot * 0.6
    const high = spot * 1.4
    const steps = 120
    const points: { price: number; pnl: number }[] = []
    for (let i = 0; i <= steps; i++) {
      const price = low + ((high - low) * i) / steps
      const intrinsic = isCall ? Math.max(price - strike, 0) : Math.max(strike - price, 0)
      points.push({ price, pnl: dir * (intrinsic - premium) * lotSize })
    }

    const pnlMax = Math.max(...points.map((p) => p.pnl), 0)
    const pnlMin = Math.min(...points.map((p) => p.pnl), 0)
    const pnlRange = pnlMax - pnlMin || 1

    const PAD = { t: 14, r: 56, b: 24, l: 8 }
    const CW = W - PAD.l - PAD.r
    const CH = H - PAD.t - PAD.b
    const toX = (price: number) => PAD.l + ((price - low) / (high - low)) * CW
    const toY = (pnl: number) => PAD.t + (1 - (pnl - pnlMin) / pnlRange) * CH

    // grid
    ctx.strokeStyle = grid
    ctx.lineWidth = 1
    ctx.setLineDash([2, 4])
    for (let i = 0; i <= 4; i++) {
      const y = PAD.t + (i / 4) * CH
      ctx.beginPath()
      ctx.moveTo(PAD.l, y)
      ctx.lineTo(W - PAD.r, y)
      ctx.stroke()
    }
    ctx.setLineDash([])

    // zero line
    const zeroY = toY(0)
    ctx.strokeStyle = textC
    ctx.lineWidth = 1
    ctx.beginPath()
    ctx.moveTo(PAD.l, zeroY)
    ctx.lineTo(W - PAD.r, zeroY)
    ctx.stroke()

    // spot marker
    const spotX = toX(spot)
    ctx.strokeStyle = accent
    ctx.lineWidth = 1
    ctx.setLineDash([3, 3])
    ctx.beginPath()
    ctx.moveTo(spotX, PAD.t)
    ctx.lineTo(spotX, H - PAD.b)
    ctx.stroke()
    ctx.setLineDash([])

    // profit/loss fill regions + line
    ctx.beginPath()
    points.forEach((p, i) => {
      const x = toX(p.price)
      const y = toY(p.pnl)
      if (i === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    })
    ctx.strokeStyle = accent
    ctx.lineWidth = 2
    ctx.stroke()

    // color segments above/below zero
    for (let i = 0; i < points.length - 1; i++) {
      const a = points[i]
      const b = points[i + 1]
      ctx.beginPath()
      ctx.moveTo(toX(a.price), toY(a.pnl))
      ctx.lineTo(toX(b.price), toY(b.pnl))
      ctx.strokeStyle = (a.pnl + b.pnl) / 2 >= 0 ? pos : neg
      ctx.lineWidth = 2.5
      ctx.stroke()
    }

    // axis labels (price)
    ctx.fillStyle = textC
    ctx.font = '10px JetBrains Mono, Consolas, monospace'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'top'
    const priceStep = (high - low) / 4
    for (let i = 0; i <= 4; i++) {
      const price = low + i * priceStep
      ctx.fillText(Math.round(price).toLocaleString('fa-IR'), toX(price), H - PAD.b + 4)
    }

    // axis labels (pnl)
    ctx.textAlign = 'left'
    ctx.textBaseline = 'middle'
    for (let i = 0; i <= 4; i++) {
      const y = PAD.t + (i / 4) * CH
      const pnl = pnlMax - (i / 4) * pnlRange
      ctx.fillText(Math.round(pnl).toLocaleString('fa-IR'), W - PAD.r + 6, y)
    }
  }, [spot, strike, premium, contractType, side, lotSize])

  const isCall = contractType === 'call'
  const breakeven = isCall ? strike + premium : strike - premium
  const maxLoss = side === 'long' ? premium * lotSize : null

  return (
    <div className="glass overflow-hidden rounded-2xl">
      <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3">
        <span className="kicker">نمودار سود و زیان در سررسید</span>
        <div className="flex gap-1">
          {(['long', 'short'] as const).map((s) => (
            <button
              key={s}
              onClick={() => setSide(s)}
              className="rounded-lg px-3 py-1.5 text-[11px] transition-all"
              style={{
                background: side === s ? 'var(--accent-soft)' : 'transparent',
                color: side === s ? 'var(--accent)' : 'var(--text-3)',
                border: `1px solid ${side === s ? 'var(--accent)' : 'var(--border)'}`,
              }}
            >
              {s === 'long' ? 'خرید (Long)' : 'فروش (Short)'}
            </button>
          ))}
        </div>
      </div>
      <div className="h-48 p-2">
        <canvas ref={canvasRef} className="h-full w-full" />
      </div>
      <div className="flex flex-wrap gap-6 border-t border-[var(--border)] px-4 py-3 text-[11px]">
        <span className="text-[var(--text-3)]">
          نقطه سر‌به‌سر: <span className="font-mono text-[var(--text-1)]">{faNum(breakeven)}</span>
        </span>
        {maxLoss != null && (
          <span className="text-[var(--text-3)]">
            حداکثر زیان: <span className="font-mono" style={{ color: 'var(--neg)' }}>{faNum(maxLoss)}</span>
          </span>
        )}
        <span className="text-[var(--text-3)]">
          قیمت فعلی پایه: <span className="font-mono" style={{ color: 'var(--accent)' }}>{faNum(spot)}</span>
        </span>
      </div>
    </div>
  )
}
