import { useEffect, useRef, useState } from 'react'
import { faNum } from '../../lib/format'

export function AnimatedNumber({ value, digits = 0 }: { value: number; digits?: number }) {
  const [display, setDisplay] = useState(0)
  const prev = useRef(0)

  useEffect(() => {
    const from = prev.current
    const to = value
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
    return () => cancelAnimationFrame(raf)
  }, [value])

  return <span className="tabular">{faNum(display, digits)}</span>
}
