import { useMemo } from 'react'
import type { CSSProperties } from 'react'
import type { Instrument } from '../../types'
import { useDataCoverage } from '../../hooks/useApi'
import { aggregateByUnderlying } from '../../lib/aggregate'
import { faNum } from '../../lib/format'

export function DataStatusPage({ instruments }: { instruments: Instrument[] }) {
  const { data: coverage, isLoading } = useDataCoverage()
  const stats = useMemo(() => aggregateByUnderlying(instruments), [instruments])
  const active = instruments.filter((i) => i.is_active).length
  const expired = instruments.length - active
  const years = useMemo(() => [2023, 2024, 2025, 2026, 2027].map((year) => ({ year, count: instruments.filter((i) => Math.floor(i.expiry_date / 10000) === year).length })), [instruments])
  const maxYear = Math.max(...years.map((y) => y.count), 1)

  return <div className="data-page h-full overflow-y-auto p-4 sm:p-7">
    <section className="data-hero"><div><span className="live-pill"><span className="live-pulse" /> ممیزی خودکار فعال است</span><h1>از کشف کد تا کندل تمیز، مسیر داده روشن است</h1><p>این صفحه نشان می‌دهد کدام بخش آرشیو بررسی شده، کدام قرارداد واقعاً معامله داشته و کجا نیاز به بازبینی وجود دارد.</p></div><div className="crawler-mark" aria-hidden="true"><i/><i/><i/><span>01</span></div></section>
    <section className="data-kpis"><DataKpi label="کل insCodeها" value={instruments.length} note="فعال و منقضی"/><DataKpi label="قرارداد فعال" value={active} note="در رجیستری فعلی" tone="var(--pos)"/><DataKpi label="قرارداد منقضی" value={expired} note="برای پژوهش تاریخی" tone="var(--accent-2)"/><DataKpi label="پوشش ممیزی روزانه" value={coverage?.coverage_pct ?? 0} suffix="٪" note={isLoading?'در حال دریافت':'بر پایه فایل‌های ذخیره‌شده'} tone="var(--accent)"/></section>
    <section className="grid gap-4 xl:grid-cols-[.8fr_1.2fr]">
      <article className="glass rounded-3xl p-5"><Header eyebrow="آرشیو زمانی" title="توزیع سررسید قراردادها"/><div className="year-bars">{years.map((y)=><div key={y.year}><span>{y.year.toLocaleString('fa-IR',{useGrouping:false})}</span><i><em style={{height:`${Math.max(4,y.count/maxYear*100)}%`}}/></i><b>{faNum(y.count)}</b></div>)}</div></article>
      <article className="glass rounded-3xl p-5"><Header eyebrow="سلامت مخزن" title="نتیجه ممیزی قراردادها"/><div className="audit-layout"><div className="audit-ring" style={{'--audit':`${coverage?.coverage_pct ?? 0}%`} as CSSProperties}><b>{faNum(coverage?.coverage_pct ?? 0,1)}٪</b><span>بررسی‌شده</span></div><div className="audit-list"><Audit label="دارای معامله" value={coverage?.with_trades ?? 0} tone="var(--pos)"/><Audit label="بدون معامله گزارش‌شده" value={coverage?.without_reported_trades ?? 0} tone="var(--accent-2)"/><Audit label="فایل ناسالم" value={coverage?.corrupt ?? 0} tone="var(--neg)"/><Audit label="هنوز بررسی‌نشده" value={coverage?.missing ?? 0} tone="var(--text-3)"/></div></div></article>
    </section>
    <section className="glass mt-4 rounded-3xl p-5"><Header eyebrow="پوشش دارایی پایه" title="وضعیت رجیستری به تفکیک دارایی"/><div className="coverage-grid">{stats.slice(0,24).map((s)=><article key={s.underlying}><div><b>{s.underlying}</b><span>{faNum(s.total)} قرارداد</span></div><i><em style={{width:`${s.total?Math.round(s.withStrike/s.total*100):0}%`}}/></i><small>{faNum(s.calls)} خرید · {faNum(s.puts)} فروش</small></article>)}</div></section>
    <p className="mt-4 text-[9px] leading-5 text-[var(--text-4)]">«بدون معامله گزارش‌شده» به‌معنای خرابی نیست؛ یعنی منبع رسمی برای بازه بررسی‌شده معامله‌ای برنگردانده است.</p>
  </div>
}
function Header({eyebrow,title}:{eyebrow:string;title:string}){return <div><span className="kicker">{eyebrow}</span><h2 className="mt-1 text-base font-black">{title}</h2></div>}
function DataKpi({label,value,note,suffix='',tone}:{label:string;value:number;note:string;suffix?:string;tone?:string}){return <article><span>{label}</span><b style={{color:tone}}>{faNum(value, suffix?1:0)}{suffix}</b><small>{note}</small></article>}
function Audit({label,value,tone}:{label:string;value:number;tone:string}){return <div><span><i style={{background:tone}}/>{label}</span><b>{faNum(value)}</b></div>}
