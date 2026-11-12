import { useEffect, useRef } from 'react'
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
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
      rightPriceScale: { borderColor: readVar('--border') },
      timeScale: { borderColor: readVar('--border'), timeVisible: true },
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

    chartRef.current = chart
    candleRef.current = candleSeries
    volRef.current = volSeries

    const resize = () => chart.applyOptions({ width: el.clientWidth, height: el.clientHeight })
    const obs = new ResizeObserver(resize)
    obs.observe(el)

    return () => {
      obs.disconnect()
      chart.remove()
    }
  }, [])

  useEffect(() => {
    if (!candleRef.current || !volRef.current) return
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
    chartRef.current?.timeScale().fitContent()
  }, [data])

  return <div ref={containerRef} className="h-full w-full" />
}
