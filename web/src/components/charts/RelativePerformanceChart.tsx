import { useEffect, useMemo, useRef } from 'react'
import { createChart, LineSeries, type IChartApi, type UTCTimestamp } from 'lightweight-charts'
import { useCandles, useUnderlyingCandles } from '../../hooks/useApi'
import { faNum } from '../../lib/format'

function css(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function RelativePerformanceChart({ insCode, underlying }: { insCode: string; underlying: string }) {
  const host = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const { data: option = [] } = useCandles(insCode, '1D')
  const { data: asset = [] } = useUnderlyingCandles(underlying)

  const series = useMemo(() => {
    const underlyingByDate = new Map(asset.map((row) => [String(row.date).replaceAll('-', ''), row.close]))
    const common = option.map((row) => ({
      date: row.ts.slice(0, 10).replaceAll('-', ''),
      option: row.close,
      underlying: underlyingByDate.get(row.ts.slice(0, 10).replaceAll('-', '')),
    })).filter((row): row is { date: string; option: number; underlying: number } => row.underlying != null && row.option > 0 && row.underlying > 0).slice(-90)
    if (common.length < 2) return null
    const optionBase = common[0].option
    const assetBase = common[0].underlying
    const toTime = (date: string) => (Date.UTC(+date.slice(0, 4), +date.slice(4, 6) - 1, +date.slice(6, 8)) / 1000) as UTCTimestamp
    return {
      option: common.map((row) => ({ time: toTime(row.date), value: (row.option / optionBase - 1) * 100 })),
      asset: common.map((row) => ({ time: toTime(row.date), value: (row.underlying / assetBase - 1) * 100 })),
      count: common.length,
    }
  }, [option, asset])

  useEffect(() => {
    const element = host.current
    if (!element || !series) return
    const chart = createChart(element, {
      width: element.clientWidth, height: element.clientHeight,
      layout: { background: { color: 'transparent' }, textColor: css('--text-3'), fontFamily: 'JetBrains Mono, monospace', fontSize: 10 },
      grid: { vertLines: { color: css('--border') }, horzLines: { color: css('--border') } },
      rightPriceScale: { borderColor: css('--border'), scaleMargins: { top: .12, bottom: .12 } },
      timeScale: { borderColor: css('--border'), rightOffset: 3 },
      crosshair: { vertLine: { color: css('--text-3') }, horzLine: { color: css('--text-3') } },
    })
    const optionLine = chart.addSeries(LineSeries, { color: css('--accent'), lineWidth: 3, priceFormat: { type: 'custom', formatter: (v: number) => `${faNum(v, 1)}٪` } })
    const assetLine = chart.addSeries(LineSeries, { color: css('--accent-2'), lineWidth: 2, lineStyle: 2, priceFormat: { type: 'custom', formatter: (v: number) => `${faNum(v, 1)}٪` } })
    optionLine.setData(series.option)
    assetLine.setData(series.asset)
    chart.timeScale().fitContent()
    chartRef.current = chart
    const observer = new ResizeObserver(() => chart.applyOptions({ width: element.clientWidth, height: element.clientHeight }))
    observer.observe(element)
    return () => { observer.disconnect(); chart.remove() }
  }, [series])

  if (!series) return null
  return <div className="glass overflow-hidden rounded-2xl">
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] px-4 py-3">
      <div><span className="kicker">Relative strength</span><b className="mt-1 block text-xs">بازده اختیار در برابر {underlying}</b></div>
      <div className="flex gap-4 font-mono text-[9px]"><span className="text-[var(--accent)]">● اختیار</span><span className="text-[var(--accent-2)]">┄ دارایی پایه</span><span className="text-[var(--text-4)]">{series.count} روز مشترک</span></div>
    </div>
    <div ref={host} className="h-56 w-full" />
  </div>
}
