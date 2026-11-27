import { motion } from 'framer-motion'
import { useMemo } from 'react'
import { useMarketQuotes, useRefreshMarket } from '../../hooks/useApi'
import type { Instrument } from '../../types'
import { faNum } from '../../lib/format'

export function HomePage({ instruments, onExplore, onSearch }: { instruments: Instrument[]; onExplore: () => void; onSearch: (query?: string) => void }) {
  const { data: quotes = [] } = useMarketQuotes()
  const refresh = useRefreshMarket()
  const liquid = useMemo(() => quotes.filter((q) => {
    const pct = q.yesterday_price > 0 ? (q.last_price / q.yesterday_price - 1) * 100 : 999
    return q.pe != null && q.volume > 0 && pct > -15 && pct < 15
  }).slice(0, 8), [quotes])
  const gainers = useMemo(() => [...quotes].filter((q) => {
    const pct = q.yesterday_price > 0 ? (q.last_price / q.yesterday_price - 1) * 100 : 999
    return q.pe != null && pct > -15 && pct < 15
  }).sort((a, b) => (b.last_price / b.yesterday_price) - (a.last_price / a.yesterday_price)).slice(0, 5), [quotes])
  const active = instruments.filter((i) => i.is_active).length
  const submitSearch = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const value = new FormData(event.currentTarget).get('symbol')?.toString() ?? ''
    onSearch(value)
  }

  return <div className="home-scroll h-full overflow-y-auto">
    <section className="relative min-h-[500px] overflow-hidden px-5 py-14 md:px-10 lg:px-14">
      <div className="market-orbit market-orbit-a" /><div className="market-orbit market-orbit-b" />
      <div className="relative z-10 grid items-center gap-10 lg:grid-cols-[1.05fr_.95fr]">
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-[var(--border-strong)] bg-[var(--surface-1)]/70 px-3 py-1.5 text-[10px] text-[var(--text-2)]">
            <span className="live-pulse" /> دیده‌بان بازار · به‌روزرسانی خودکار هر دو دقیقه
          </div>
          <h1 className="max-w-2xl text-4xl font-black leading-[1.35] md:text-6xl">بازار اختیار را<br/><span className="heading-brand">قبل از حرکتش ببین.</span></h1>
          <p className="mt-5 max-w-xl text-sm leading-8 text-[var(--text-2)]">ترمینال تحلیل اختیار معامله ایران؛ قیمت زنده، ارزش‌گذاری، یونانی‌ها، واگرایی با دارایی پایه و ساخت پورتفولیو—در یک نمای واحد.</p>
          <form onSubmit={submitSearch} className="hero-search mt-8 flex max-w-xl items-center gap-2 p-1.5">
            <span className="mr-2 text-xl text-[var(--accent)]">⌕</span>
            <input name="symbol" autoComplete="off" placeholder="نام قرارداد، دارایی پایه یا insCode را بنویسید…" className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm outline-none placeholder:text-[var(--text-4)]" />
            <button className="hero-cta px-5 py-2.5 text-xs font-bold">پیدا کن</button>
          </form>
          <div className="mt-3 flex items-center gap-3"><button onClick={onExplore} className="text-[11px] text-[var(--text-3)] transition hover:text-[var(--accent)]">مشاهده نقشه کامل بازار ←</button><span className="text-[9px] text-[var(--text-4)]">میان‌بر جست‌وجو: Ctrl + K</span></div>
          <div className="mt-10 grid max-w-xl grid-cols-3 gap-2">
            <HeroMetric label="قرارداد فعال" value={active} /><HeroMetric label="کل بازار" value={quotes.length} /><HeroMetric label="کل آرشیو" value={instruments.length} />
          </div>
        </motion.div>

        <motion.div initial={{ opacity: 0, x: -24 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: .12 }} className="market-console">
          <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3"><div><span className="kicker">Market pulse</span><b className="mt-1 block text-sm">نبض لحظه‌ای بازار</b></div><button disabled={refresh.isPending} onClick={() => refresh.mutate()} className="refresh-button">{refresh.isPending ? 'در حال دریافت…' : '↻ تازه‌سازی'}</button></div>
          <div className="grid grid-cols-2 gap-px bg-[var(--border)] sm:grid-cols-4">
            {liquid.slice(0, 4).map((q) => <PulseCard key={q.ins_code} symbol={q.symbol} price={q.last_price} yesterday={q.yesterday_price} />)}
          </div>
          <div className="p-4">
            <div className="mb-3 flex items-center justify-between"><span className="kicker">بیشترین رشد</span><span className="font-mono text-[9px] text-[var(--text-4)]">TSETMC LIVE</span></div>
            <div className="space-y-2">{gainers.map((q, i) => { const pct=(q.last_price/q.yesterday_price-1)*100; return <div key={q.ins_code} className="grid grid-cols-[22px_1fr_auto_auto] items-center gap-3 rounded-lg px-2 py-2 hover:bg-[var(--surface-2)]"><span className="font-mono text-[10px] text-[var(--text-4)]">0{i+1}</span><div><b className="text-xs">{q.symbol}</b><small className="mr-2 text-[9px] text-[var(--text-4)]">P/E {q.pe ?? '—'}</small></div><span className="font-mono text-[11px]">{faNum(q.last_price)}</span><span className="rounded-md bg-[var(--pos-soft)] px-2 py-1 font-mono text-[10px] text-[var(--pos)]">+{pct.toFixed(1)}٪</span></div>})}</div>
          </div>
        </motion.div>
      </div>
    </section>

    <section className="px-5 pb-12 md:px-10 lg:px-14"><div className="feature-rail"><Feature n="01" title="ارزش‌گذاری چندلایه" text="قیمت بازار، Black–Scholes، IV و Greeks را کنار هم بخوانید."/><Feature n="02" title="واگرایی هوشمند" text="حرکت سهم پایه و اختیار را مقایسه کنید و lag را سریع ببینید."/><Feature n="03" title="پورتفولیوی سناریومحور" text="سود و زیان، تخصیص و ریسک موقعیت‌ها را به شکل بصری مدیریت کنید."/></div></section>
  </div>
}

function HeroMetric({label,value}:{label:string;value:number}) { return <div className="border-r border-[var(--border)] pr-3 first:border-0 first:pr-0"><b className="block font-mono text-xl text-[var(--text-1)]">{faNum(value)}</b><span className="text-[9px] text-[var(--text-3)]">{label}</span></div> }
function PulseCard({symbol,price,yesterday}:{symbol:string;price:number;yesterday:number}) { const pct=yesterday?(price/yesterday-1)*100:0; return <div className="bg-[var(--surface-1)] p-3"><span className="text-[10px] text-[var(--text-3)]">{symbol}</span><b className="mt-2 block font-mono text-sm">{faNum(price)}</b><small className="font-mono" style={{color:pct>=0?'var(--pos)':'var(--neg)'}}>{pct>=0?'+':''}{pct.toFixed(1)}٪</small></div> }
function Feature({n,title,text}:{n:string;title:string;text:string}) { return <div className="feature-cell"><span className="font-mono text-[10px] text-[var(--accent)]">{n}</span><b className="mt-4 block text-base">{title}</b><p className="mt-2 text-[11px] leading-6 text-[var(--text-3)]">{text}</p></div> }
