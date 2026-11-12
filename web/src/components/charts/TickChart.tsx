import { useEffect, useRef } from 'react'
import { createChart, AreaSeries, type IChartApi, type ISeriesApi, type UTCTimestamp } from 'lightweight-charts'
import type { Tick } from '../../types'

function readVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function TickChart({ data }: { data: Tick[] }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const seriesRef = useRef<ISeriesApi<'Area'> | null>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    const chart = createChart(el, {
      width: el.clientWidth,
      height: el.clientHeight,
      layout: { background: { color: 'transparent' }, textColor: readVar('--text-3'), fontFamily: 'JetBrains Mono, monospace', fontSize: 10 },
      grid: { vertLines: { color: readVar('--border') }, horzLines: { color: readVar('--border') } },
      rightPriceScale: { borderColor: readVar('--border') },
      timeScale: { borderColor: readVar('--border'), timeVisible: true, secondsVisible: true },
    })

    const series = chart.addSeries(AreaSeries, {
      lineColor: readVar('--accent'),
      topColor: readVar('--accent') + '55',
      bottomColor: readVar('--accent') + '00',
      lineWidth: 2,
    })

    chartRef.current = chart
    seriesRef.current = series

    const resize = () => chart.applyOptions({ width: el.clientWidth, height: el.clientHeight })
    const obs = new ResizeObserver(resize)
    obs.observe(el)
    return () => {
      obs.disconnect()
      chart.remove()
    }
  }, [])

  useEffect(() => {
    if (!seriesRef.current) return
    const sorted = [...data].sort((a, b) => a.ts_tehran.localeCompare(b.ts_tehran))
    seriesRef.current.setData(
      sorted.map((t) => ({
        time: (new Date(t.ts_tehran).getTime() / 1000) as UTCTimestamp,
        value: t.price,
      })),
    )
    chartRef.current?.timeScale().fitContent()
  }, [data])

  return <div ref={containerRef} className="h-full w-full" />
}
