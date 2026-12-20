import { useEffect, useState } from 'react'
import { Activity, FlaskConical, ShieldCheck } from 'lucide-react'
import { api } from '../../api/client'
import type { ResearchRun } from '../../types'

export function ResearchPage() {
  const [runs, setRuns] = useState<ResearchRun[]>([])
  const [selected, setSelected] = useState<ResearchRun | null>(null)
  useEffect(() => { api.researchRuns().then((items) => { setRuns(items); setSelected(items[0] ?? null) }).catch(() => undefined) }, [])
  return <div className="h-full overflow-y-auto p-4 sm:p-6" dir="rtl">
    <div className="mx-auto max-w-7xl"><div className="mb-5 flex items-center gap-3"><FlaskConical className="text-[var(--accent)]"/><div><h1 className="text-xl font-bold">آزمایشگاه معاملات جفتی</h1><p className="text-xs text-[var(--text-3)]">نتایج خارج از نمونه، پس از هزینهٔ معامله و قرض سهم</p></div></div>
    {!selected ? <div className="glass rounded-2xl border p-10 text-center text-sm text-[var(--text-3)]">هنوز آزمایشی ثبت نشده؛ از فرمان pairs-backtest استفاده کنید.</div> : <>
      <div className="mb-4 flex gap-2 overflow-x-auto">{runs.map(run => <button key={run.run_id} onClick={() => setSelected(run)} className="rounded-xl border px-4 py-2 text-xs" style={{borderColor:selected.run_id===run.run_id?'var(--accent)':'var(--border)',background:'var(--surface-2)'}}>{run.symbols.join(' / ')}</button>)}</div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{[
        ['بازده خالص', `${(selected.metrics.total_return*100).toFixed(1)}٪`],['نسبت شارپ', selected.metrics.sharpe.toFixed(2)],['بیشترین افت', `${(selected.metrics.max_drawdown*100).toFixed(1)}٪`],['تعداد معامله', String(selected.metrics.trade_count)]
      ].map(([label,value]) => <div className="glass rounded-2xl border p-4" key={label}><span className="text-xs text-[var(--text-3)]">{label}</span><div className="mt-2 font-mono text-2xl font-bold">{value}</div></div>)}</div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2"><section className="glass rounded-2xl border p-5"><h2 className="mb-4 flex items-center gap-2 font-bold"><Activity size={17}/>رابطهٔ آماری</h2><dl className="grid grid-cols-2 gap-3 text-sm"><dt>آماره ADF</dt><dd className="font-mono">{selected.cointegration.adf_stat.toFixed(3)}</dd><dt>نسبت پوشش</dt><dd className="font-mono">{selected.cointegration.beta.toFixed(3)}</dd><dt>نیمه‌عمر فاصله</dt><dd>{selected.cointegration.half_life.toFixed(1)} روز</dd><dt>شروع آزمون</dt><dd>{selected.split_date}</dd></dl></section>
      <section className="glass rounded-2xl border p-5"><h2 className="mb-4 flex items-center gap-2 font-bold"><ShieldCheck size={17}/>پایداری پارامترها</h2><div className="space-y-2">{selected.sensitivity.slice(0,6).map((row,i)=><div key={i} className="grid grid-cols-4 rounded-lg bg-[var(--surface-2)] p-2 text-xs"><span>{row.lookback} روز</span><span>z={row.entry_z}</span><span>{(row.total_return*100).toFixed(1)}٪</span><span>{row.sharpe.toFixed(2)}</span></div>)}</div></section></div>
    </>}</div></div>
}
