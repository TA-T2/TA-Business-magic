import { useEffect, useRef } from 'react'
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'
import type { Candle } from '../../types'

function readVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function CandleChart({ data }: { data: Candle[] }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const candleRef = useRef<ISeriesApi<'Candlestick'> | null>(null)
  const volRef = useRef<ISeriesApi<'Histogram'> | null>(null)
  const maRef = useRef<ISeriesApi<'Line'> | null>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    const chart = createChart(el, {
      width: el.clientWidth,
      height: el.clientHeight,
      layout: {
        background: { color: 'transparent' },
        textColor: readVar('--text-3'),
        fontFamily: 'JetBrains Mono, monospace',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: readVar('--border'), style: 1 },
        horzLines: { color: readVar('--border'), style: 1 },
      },
      rightPriceScale: { borderColor: readVar('--border'), autoScale: true, entireTextOnly: true },
      timeScale: { borderColor: readVar('--border'), timeVisible: true, rightOffset: 5, barSpacing: 9, minBarSpacing: 3 },
      crosshair: {
        vertLine: { color: readVar('--accent'), width: 1, labelBackgroundColor: readVar('--accent') },
        horzLine: { color: readVar('--accent'), width: 1, labelBackgroundColor: readVar('--accent') },
      },
    })

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: readVar('--pos'),
      downColor: readVar('--neg'),
      borderUpColor: readVar('--pos'),
      borderDownColor: readVar('--neg'),
      wickUpColor: readVar('--pos'),
      wickDownColor: readVar('--neg'),
      priceScaleId: 'right',
    })
    candleSeries.priceScale().applyOptions({ scaleMargins: { top: 0.05, bottom: 0.25 } })

    const volSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' },
      priceScaleId: 'vol',
    })
    volSeries.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } })

    const maSeries = chart.addSeries(LineSeries, {
      color: readVar('--accent-2'),
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerRadius: 3,
    })

    chartRef.current = chart
    candleRef.current = candleSeries
    volRef.current = volSeries
    maRef.current = maSeries

    const resize = () => chart.applyOptions({ width: el.clientWidth, height: el.clientHeight })
    const obs = new ResizeObserver(resize)
    obs.observe(el)

    return () => {
      obs.disconnect()
      chart.remove()
    }
  }, [])

  useEffect(() => {
    if (!candleRef.current || !volRef.current || !maRef.current) return
    const sorted = [...data].sort((a, b) => a.ts.localeCompare(b.ts))
    const candleData = sorted.map((c) => ({
      time: (new Date(c.ts).getTime() / 1000) as UTCTimestamp,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }))
    const volData = sorted.map((c) => ({
      time: (new Date(c.ts).getTime() / 1000) as UTCTimestamp,
      value: c.volume,
      color: c.close >= c.open ? readVar('--pos') + '55' : readVar('--neg') + '55',
    }))
    candleRef.current.setData(candleData)
    volRef.current.setData(volData)
    const period = Math.min(10, sorted.length)
    const maData = sorted.map((c, index) => {
      if (index < period - 1) return null
      const value = sorted.slice(index - period + 1, index + 1).reduce((sum, row) => sum + row.close, 0) / period
      return { time: (new Date(c.ts).getTime() / 1000) as UTCTimestamp, value }
    }).filter((row): row is { time: UTCTimestamp; value: number } => row !== null)
    maRef.current.setData(maData)
    chartRef.current?.timeScale().fitContent()
  }, [data])

  return <div className="relative h-full w-full"><div className="pointer-events-none absolute right-3 top-2 z-10 flex gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface-1)]/80 px-2.5 py-1 text-[9px] backdrop-blur"><span className="text-[var(--text-3)]">OHLC</span><span className="text-[var(--accent-2)]">MA10</span><span className="text-[var(--accent)]">حجم</span></div><div ref={containerRef} className="h-full w-full" /></div>
}
