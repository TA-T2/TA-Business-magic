import { useMemo } from 'react'
import type { CSSProperties } from 'react'
import { motion } from 'framer-motion'
import type { Instrument } from '../../types'
import { useDataCoverage, useMarketQuotes, useRefreshMarket } from '../../hooks/useApi'
import { aggregateByUnderlying } from '../../lib/aggregate'
import { faDate, faNum } from '../../lib/format'

export function MarketOverview({ instruments, onSelect, onExplore }: { instruments: Instrument[]; onSelect: (item: Instrument) => void; onExplore: () => void }) {
  const { data: quotes = [] } = useMarketQuotes()
  const { data: coverage } = useDataCoverage()
  const refresh = useRefreshMarket()
  const groups = useMemo(() => aggregateByUnderlying(instruments), [instruments])
  const movers = useMemo(() => quotes.filter((q) => q.yesterday_price > 0 && q.pe != null).map((q) => ({ ...q, change: (q.last_price / q.yesterday_price - 1) * 100 })).filter((q) => Math.abs(q.change) < 15).sort((a, b) => Math.abs(b.change) - Math.abs(a.change)).slice(0, 8), [quotes])
  const expiries = useMemo(() => instruments.filter((i) => i.expiry_date).sort((a, b) => a.expiry_date - b.expiry_date).slice(0, 8), [instruments])

  return <div className="overview-page h-full overflow-y-auto p-4 sm:p-6 lg:p-8">
    <section className="overview-hero">
      <div><span className="kicker">تصویر روز بازار</span><h1>نبض بازار، بدون انبوه عددهای بی‌ربط</h1><p>جهت حرکت سهام، تعادل قراردادهای خرید و فروش و سلامت داده‌ها در یک قاب دیده می‌شود.</p></div>
      <button onClick={() => refresh.mutate()} disabled={refresh.isPending}>{refresh.isPending ? 'در حال دریافت…' : 'تازه‌سازی دیده‌بان'}</button>
    </section>

    <section className="overview-kpis">
      <Kpi label="نمادهای دیده‌بان" value={faNum(quotes.length)} note="قیمت و حجم لحظه‌ای" tone="accent" />
      <Kpi label="دارایی‌های پایه" value={faNum(groups.length)} note="در زنجیره‌های اختیار" tone="violet" />
      <Kpi label="پوشش آرشیو" value={`${faNum(coverage?.coverage_pct ?? 0, 1)}٪`} note={coverage ? `${faNum(coverage.with_trades)} قرارداد دارای معامله` : 'در حال بررسی'} tone="positive" />
      <Kpi label="فایل ناسالم" value={faNum(coverage?.corrupt ?? 0)} note="باید صفر باقی بماند" tone={coverage?.corrupt ? 'negative' : 'positive'} />
    </section>

    <section className="grid gap-4 xl:grid-cols-[1.15fr_.85fr]">
      <div className="glass rounded-3xl p-5"><SectionTitle eyebrow="جابه‌جایی نقدینگی" title="فعال‌ترین حرکت‌های امروز" /><div className="mt-4 grid gap-2 sm:grid-cols-2">{movers.map((q, i) => <motion.div initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} transition={{delay:i*.035}} key={q.ins_code} className="mover-row"><div><b>{q.symbol}</b><span>{faNum(q.volume)} حجم</span></div><div><b className="font-mono">{faNum(q.last_price)}</b><span className="font-mono" style={{color:q.change>=0?'var(--pos)':'var(--neg)'}}>{q.change>=0?'+':''}{faNum(q.change,1)}٪</span></div></motion.div>)}</div></div>
      <div className="glass rounded-3xl p-5"><SectionTitle eyebrow="تعادل اختیار" title="ترکیب قراردادها بر اساس دارایی" /><div className="mt-5 space-y-4">{groups.slice(0,7).map((g) => <button key={g.underlying} onClick={() => { const item=instruments.find((i)=>i.underlying===g.underlying); if(item) onSelect(item) }} className="ratio-row"><span>{g.underlying}</span><i><em style={{width:`${g.callRatio*100}%`}} /></i><small>{faNum(g.callRatio*100,0)}٪ خرید</small></button>)}</div><button className="mt-5 text-[10px] text-[var(--accent)]" onClick={onExplore}>باز کردن نقشه کامل بازار ←</button></div>
    </section>

    <section className="mt-4 grid gap-4 lg:grid-cols-2">
      <div className="glass rounded-3xl p-5"><SectionTitle eyebrow="تقویم ریسک" title="سررسیدهایی که نزدیک‌ترند" /><div className="mt-4 overflow-hidden rounded-2xl border border-[var(--border)]">{expiries.map((i) => <button key={i.ins_code} onClick={() => onSelect(i)} className="expiry-row"><span><b>{i.name}</b><small>{i.underlying || 'دارایی پایه نامشخص'}</small></span><span>{faDate(i.expiry_date)}</span></button>)}</div></div>
      <div className="glass rounded-3xl p-5"><SectionTitle eyebrow="کیفیت داده" title="قبل از تحلیل، سلامت ورودی را ببینید" /><div className="coverage-gauge"><div style={{'--coverage':`${coverage?.coverage_pct ?? 0}%`} as CSSProperties}><b>{faNum(coverage?.coverage_pct ?? 0,1)}٪</b><span>پوشش</span></div><ul><li><span className="status-dot positive" />دارای معامله <b>{faNum(coverage?.with_trades ?? 0)}</b></li><li><span className="status-dot warning" />بدون معامله گزارش‌شده <b>{faNum(coverage?.without_reported_trades ?? 0)}</b></li><li><span className="status-dot negative" />فایل ناسالم <b>{faNum(coverage?.corrupt ?? 0)}</b></li></ul></div></div>
    </section>
  </div>
}

function Kpi({label,value,note,tone}:{label:string;value:string;note:string;tone:string}) { return <article className={`overview-kpi ${tone}`}><span>{label}</span><b>{value}</b><small>{note}</small></article> }
function SectionTitle({eyebrow,title}:{eyebrow:string;title:string}) { return <div><span className="kicker">{eyebrow}</span><h2 className="mt-1 text-base font-black">{title}</h2></div> }
