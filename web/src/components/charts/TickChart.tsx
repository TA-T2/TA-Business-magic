import { useEffect, useRef } from 'react'
import { createChart, AreaSeries, HistogramSeries, type IChartApi, type ISeriesApi, type UTCTimestamp } from 'lightweight-charts'
import type { Tick } from '../../types'

function readVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function TickChart({ data }: { data: Tick[] }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const seriesRef = useRef<ISeriesApi<'Area'> | null>(null)
  const volumeRef = useRef<ISeriesApi<'Histogram'> | null>(null)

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
    series.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.3 } })
    const volume = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' }, priceScaleId: 'volume', color: readVar('--accent-2') + '66',
    })
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.78, bottom: 0 } })

    chartRef.current = chart
    seriesRef.current = series
    volumeRef.current = volume

    const resize = () => chart.applyOptions({ width: el.clientWidth, height: el.clientHeight })
    const obs = new ResizeObserver(resize)
    obs.observe(el)
    return () => {
      obs.disconnect()
      chart.remove()
    }
  }, [])

  useEffect(() => {
    if (!seriesRef.current || !volumeRef.current) return
    const bySecond = new Map<number, { price: number; volume: number }>()
    for (const tick of data) {
      const raw = tick.ts_utc || tick.ts_tehran
      const millis = Date.parse(raw.includes('T') ? raw : raw.replace(' ', 'T'))
      if (!Number.isFinite(millis)) continue
      const second = Math.floor(millis / 1000)
      const previous = bySecond.get(second)
      bySecond.set(second, { price: tick.price, volume: (previous?.volume ?? 0) + tick.volume })
    }
    const points = [...bySecond.entries()].sort(([a], [b]) => a - b)
    seriesRef.current.setData(points.map(([time, row]) => ({ time: time as UTCTimestamp, value: row.price })))
    volumeRef.current.setData(points.map(([time, row]) => ({ time: time as UTCTimestamp, value: row.volume })))
    chartRef.current?.timeScale().fitContent()
  }, [data])

  return <div ref={containerRef} className="h-full w-full" />
}
