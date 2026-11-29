import { motion } from 'framer-motion'
import { useMemo, useState } from 'react'
import type { Instrument } from '../../types'
import { aggregateByUnderlying } from '../../lib/aggregate'
import { Heatmap } from '../heatmap/Heatmap'
import { faDate, faNum } from '../../lib/format'
import { AnimatedNumber } from '../ui/AnimatedNumber'
import { useDataCoverage, useMarketQuotes, useRefreshMarket, useUnderlyingQuotes } from '../../hooks/useApi'

export function Dashboard({ instruments, onSelectUnderlying }: { instruments: Instrument[]; onSelectUnderlying: (u: string) => void }) {
  const [mode, setMode] = useState<'map'|'screener'>('map')
  const [kind, setKind] = useState<'all'|'call'|'put'>('all')
  const [activity, setActivity] = useState<'all'|'active'|'expired'>('all')
  const [query, setQuery] = useState('')
  const stats = useMemo(() => aggregateByUnderlying(instruments), [instruments])
  const { data: market = [] } = useMarketQuotes()
  const { data: underlyingQuotes = [] } = useUnderlyingQuotes()
  const refresh = useRefreshMarket()
  const { data: coverage } = useDataCoverage()
  const breadth = useMemo(() => market.filter((q) => q.pe != null && q.yesterday_price > 0).reduce((acc, q) => {
    const pct = (q.last_price / q.yesterday_price - 1) * 100
    if (pct > .05) acc.up++; else if (pct < -.05) acc.down++; else acc.flat++
    acc.value += q.value
    return acc
  }, { up: 0, down: 0, flat: 0, value: 0 }), [market])
  const breadthTotal = breadth.up + breadth.down + breadth.flat || 1
  const marketChanges = useMemo(() => new Map(underlyingQuotes.filter((q) => q.yesterday_price && q.last_price != null).map((q) => [normalizeSymbol(q.underlying), (q.last_price! / q.yesterday_price! - 1) * 100])), [underlyingQuotes])

  const nearestExpiries = useMemo(
    () =>
      stats
        .filter((s) => s.nearestExpiry)
        .sort((a, b) => (a.nearestExpiry! - b.nearestExpiry!))
        .slice(0, 8),
    [stats],
  )

  const totalCalls = instruments.filter((i) => i.contract_type === 'call').length
  const totalPuts = instruments.filter((i) => i.contract_type === 'put').length
  const filtered = useMemo(() => instruments.filter((i) => (kind==='all'||i.contract_type===kind) && (activity==='all'||(activity==='active'?i.is_active:!i.is_active)) && (!query.trim()||`${i.name}${i.underlying}${i.ins_code}`.includes(query.trim()))).slice(0,250), [instruments,kind,activity,query])

  return (
    <div className="flex h-full flex-col gap-4 overflow-y-auto px-3 py-4 sm:gap-5 sm:p-6">
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between"
      >
        <div>
          <span className="kicker mb-1.5 block">نمای روز بازار</span>
          <h2 className="heading-brand text-2xl">نقشه بازار اختیار</h2>
          <p className="mt-1 max-w-md text-[12px] leading-relaxed text-[var(--text-3)]">
            اندازه هر خانه از تعداد قراردادها می‌آید. سبز یعنی رشد دارایی پایه و قرمز یعنی افت قیمت امروز.
          </p>
        </div>

        <button onClick={() => refresh.mutate()} disabled={refresh.isPending} className="rounded-xl border border-[var(--border)] bg-[var(--surface-1)] px-4 py-2 text-[10px] text-[var(--accent)]">{refresh.isPending ? 'در حال تازه‌سازی…' : '↻ تازه‌سازی بازار'}</button>

        <div className="grid w-full grid-cols-3 gap-2 lg:w-auto">
          <MiniStat label="دارایی پایه" value={stats.length} color="var(--accent)" />
          <MiniStat label="اختیار خرید" value={totalCalls} color="var(--call)" />
          <MiniStat label="اختیار فروش" value={totalPuts} color="var(--put)" />
        </div>
      </motion.div>

      <div className="glass grid gap-5 rounded-2xl p-5 lg:grid-cols-[1fr_1.6fr]">
        <div><span className="kicker">عرض بازار</span><h3 className="mt-2 text-base font-bold">امروز چند نماد مثبت‌اند؟</h3><p className="mt-2 text-[10px] leading-6 text-[var(--text-3)]">این بخش مستقیماً از دیده‌بان سهام می‌آید و به تعداد قراردادهای اختیار وابسته نیست.</p><div className="mt-4 font-mono text-xl font-bold">{faNum(Math.round(breadth.value / 1e9))}<small className="mr-1 text-[9px] font-normal text-[var(--text-3)]">میلیارد ریال ارزش</small></div></div>
        <div className="flex flex-col justify-center"><div className="flex h-12 overflow-hidden rounded-xl border border-[var(--border)]"><BreadthSegment value={breadth.up} total={breadthTotal} color="var(--pos)" label="مثبت"/><BreadthSegment value={breadth.flat} total={breadthTotal} color="var(--accent-2)" label="خنثی"/><BreadthSegment value={breadth.down} total={breadthTotal} color="var(--neg)" label="منفی"/></div><div className="mt-3 grid grid-cols-3 text-center font-mono text-[10px]"><span className="text-[var(--pos)]">{faNum(breadth.up)} مثبت</span><span className="text-[var(--accent-2)]">{faNum(breadth.flat)} خنثی</span><span className="text-[var(--neg)]">{faNum(breadth.down)} منفی</span></div></div>
      </div>

      {coverage && <div className="coverage-rail">
        <div><span className="kicker">پوشش داده</span><b className="mt-1 block text-sm">چقدر از آرشیو بررسی شده است؟</b></div>
        <CoverageCell label="بررسی‌شده" value={`${coverage.coverage_pct.toFixed(1)}٪`} color="var(--accent)" />
        <CoverageCell label="دارای معامله" value={faNum(coverage.with_trades)} color="var(--pos)" />
        <CoverageCell label="بدون معامله ثبت‌شده" value={faNum(coverage.without_reported_trades)} color="var(--accent-2)" />
        <CoverageCell label="فایل خراب" value={faNum(coverage.corrupt)} color={coverage.corrupt ? 'var(--neg)' : 'var(--pos)'} />
        <div className="col-span-full h-1.5 overflow-hidden rounded-full bg-[var(--surface-3)] lg:col-span-5"><div className="h-full rounded-full bg-[var(--brand-gradient)] transition-all duration-700" style={{width:`${coverage.coverage_pct}%`}} /></div>
      </div>}

      <div className="screener-tools"><div className="view-switch"><button className={mode==='map'?'active':''} onClick={()=>setMode('map')}>نقشه حرارتی</button><button className={mode==='screener'?'active':''} onClick={()=>setMode('screener')}>جدول اسکرینر</button></div>{mode==='screener'&&<><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="جست‌وجوی نماد، دارایی پایه یا insCode…"/><select value={kind} onChange={e=>setKind(e.target.value as typeof kind)}><option value="all">همه نوع‌ها</option><option value="call">اختیار خرید</option><option value="put">اختیار فروش</option></select><select value={activity} onChange={e=>setActivity(e.target.value as typeof activity)}><option value="all">فعال و منقضی</option><option value="active">فقط فعال</option><option value="expired">فقط منقضی</option></select></>}</div>

      {mode === 'map' ? <motion.div
        initial={{ opacity: 0, scale: 0.98 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.08 }}
        className="glass market-map-shell relative h-[520px] flex-shrink-0 overflow-hidden rounded-2xl p-2.5 sm:h-[440px]"
      >
        <div className="market-map-legend"><span>افت شدید</span><i /><span>بدون تغییر</span><i /><span>رشد شدید</span><small>رنگ بر پایه بازده روز دارایی پایه است</small></div>
        <div className="h-[calc(100%-34px)]"><Heatmap data={stats} changes={marketChanges} onSelect={onSelectUnderlying} /></div>
      </motion.div> : <div className="glass screener-table rounded-2xl"><table><thead><tr><th>نماد</th><th>دارایی پایه</th><th>نوع</th><th>قیمت اعمال</th><th>سررسید</th><th>وضعیت</th></tr></thead><tbody>{filtered.map(i=><tr key={i.ins_code} onClick={()=>onSelectUnderlying(i.underlying)}><td>{i.name}</td><td>{i.underlying||'—'}</td><td><span className={i.contract_type}>{i.contract_type==='call'?'خرید':'فروش'}</span></td><td>{faNum(i.strike)}</td><td>{faDate(i.expiry_date)}</td><td>{i.is_active?<b className="active">فعال</b>:<b>منقضی</b>}</td></tr>)}</tbody></table><footer>{faNum(filtered.length)} نتیجه نخست نمایش داده شد</footer></div>}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Panel title="نزدیک‌ترین سررسیدها" icon="◷">
          <Rows>
            {nearestExpiries.map((s, idx) => (
              <Row key={s.underlying} idx={idx} onClick={() => onSelectUnderlying(s.underlying)}>
                <td className="py-2 pr-2 font-medium text-[var(--text-1)]">{s.underlying}</td>
                <td className="py-2 text-[var(--text-3)]">{faDate(s.nearestExpiry!)}</td>
                <td className="py-2 text-left text-[var(--text-3)]">{faNum(s.total)} قرارداد</td>
              </Row>
            ))}
          </Rows>
        </Panel>

        <Panel title="بیشترین تعداد قرارداد" icon="◆">
          <Rows>
            {stats.slice(0, 8).map((s, idx) => (
              <Row key={s.underlying} idx={idx} onClick={() => onSelectUnderlying(s.underlying)}>
                <td className="py-2 pr-2 font-medium text-[var(--text-1)]">{s.underlying}</td>
                <td className="py-2 text-[var(--text-3)]">
                  <span style={{ color: 'var(--call)' }}>{s.calls}C</span> / <span style={{ color: 'var(--put)' }}>{s.puts}P</span>
                </td>
                <td className="py-2 text-left font-semibold" style={{ color: 'var(--accent)' }}>
                  {faNum(s.total)}
                </td>
              </Row>
            ))}
          </Rows>
        </Panel>
      </div>
    </div>
  )
}

function normalizeSymbol(value: string) {
  return value.replaceAll('ي', 'ی').replaceAll('ك', 'ک').replace(/\s+/g, '').toLowerCase()
}

function CoverageCell({label,value,color}:{label:string;value:string;color:string}) { return <div className="border-r border-[var(--border)] pr-4"><small className="block text-[9px] text-[var(--text-4)]">{label}</small><b className="mt-1 block font-mono text-sm" style={{color}}>{value}</b></div> }

function BreadthSegment({value,total,color,label}:{value:number;total:number;color:string;label:string}) { return <div className="flex items-center justify-center overflow-hidden text-[9px] font-bold text-[#07100e] transition-all" style={{width:`${Math.max(4,value/total*100)}%`,background:color}} title={`${label}: ${value}`}>{value/total>.12?label:''}</div> }

function MiniStat({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="glass flex min-w-[88px] flex-col items-center gap-0.5 rounded-xl px-4 py-2.5">
      <span className="font-mono text-base font-bold" style={{ color }}>
        <AnimatedNumber value={value} />
      </span>
      <span className="text-[10px] text-[var(--text-3)]">{label}</span>
    </div>
  )
}

function Panel({ title, icon, children }: { title: string; icon: string; children: React.ReactNode }) {
  return (
    <div className="glass glass-top-accent rounded-2xl p-4">
      <h3 className="mb-3 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-[var(--text-3)]">
        <span style={{ color: 'var(--accent)' }}>{icon}</span>
        {title}
      </h3>
      <table className="w-full font-mono text-xs">
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}

function Rows({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}

function Row({ idx, onClick, children }: { idx: number; onClick: () => void; children: React.ReactNode }) {
  return (
    <motion.tr
      initial={{ opacity: 0, x: -4 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: idx * 0.03 }}
      onClick={onClick}
      className="cursor-pointer border-b border-[var(--border)] transition-colors last:border-0 hover:bg-[var(--surface-2)]"
    >
      {children}
    </motion.tr>
  )
}
