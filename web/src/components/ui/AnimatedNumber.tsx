import { useEffect, useRef, useState } from 'react'
import { faNum } from '../../lib/format'

export function AnimatedNumber({ value, digits = 0 }: { value: number; digits?: number }) {
  // Start at the real value, not 0 — avoids a "stuck at zero" first paint
  // if the animation's rAF loop gets throttled (e.g. a backgrounded tab).
  const [display, setDisplay] = useState(value)
  const prev = useRef(value)

  useEffect(() => {
    const from = prev.current
    const to = value
    if (from === to) return

    const duration = 600
    const start = performance.now()

    let raf: number
    function tick(now: number) {
      const t = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - t, 3)
      setDisplay(from + (to - from) * eased)
      if (t < 1) raf = requestAnimationFrame(tick)
      else prev.current = to
    }
    raf = requestAnimationFrame(tick)

    // Safety net: guarantee the final value lands even if rAF is throttled
    // (backgrounded/inactive tabs commonly pause or slow requestAnimationFrame).
    const settle = window.setTimeout(() => {
      setDisplay(to)
      prev.current = to
    }, duration + 100)

    return () => {
      cancelAnimationFrame(raf)
      window.clearTimeout(settle)
    }
  }, [value])

  return <span className="tabular">{faNum(display, digits)}</span>
}
