import { motion } from 'framer-motion'
import { useMemo, useState } from 'react'
import { useMarketQuotes, useRefreshMarket } from '../../hooks/useApi'
import type { Instrument } from '../../types'
import { faDigits, faNum } from '../../lib/format'

export function HomePage({ instruments, onExplore, onLearn, onSearch }: { instruments: Instrument[]; onExplore: () => void; onLearn: () => void; onSearch: (query?: string) => void }) {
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
    <section className="home-hero relative min-h-[500px] overflow-hidden px-5 py-14 md:px-10 lg:px-14">
      <div className="market-orbit market-orbit-a" /><div className="market-orbit market-orbit-b" />
      <div className="relative z-10 grid items-center gap-10 lg:grid-cols-[1.05fr_.95fr]">
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-[var(--border-strong)] bg-[var(--surface-1)]/70 px-3 py-1.5 text-[10px] text-[var(--text-2)]">
            <span className="live-pulse" /> بازار وصل است؛ قیمت‌ها هر دو دقیقه تازه می‌شوند
          </div>
          <h1 className="max-w-2xl text-4xl font-black leading-[1.35] md:text-6xl">قبل از معامله،<br/><span className="heading-brand">تصویر کامل را ببینید.</span></h1>
          <p className="mt-5 max-w-xl text-sm leading-8 text-[var(--text-2)]">قیمت اختیار را تنها نبینید. حرکت سهم پایه، ارزش نظری، نوسان ضمنی و ریسک موقعیت را کنار هم بگذارید؛ بعد تصمیم بگیرید.</p>
          <form onSubmit={submitSearch} className="hero-search mt-8 flex max-w-xl items-center gap-2 p-1.5">
            <span className="mr-2 text-xl text-[var(--accent)]">⌕</span>
            <input name="symbol" autoComplete="off" placeholder="نام قرارداد، دارایی پایه یا insCode را بنویسید…" className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm outline-none placeholder:text-[var(--text-4)]" />
            <button className="hero-cta px-5 py-2.5 text-xs font-bold">جست‌وجو</button>
          </form>
          <div className="mt-3 flex flex-wrap items-center gap-2">{['اهرم','ضستا','خودرو','فملی','وبملت'].map((s)=><button key={s} onClick={()=>onSearch(s)} className="quick-chip">{s}</button>)}<span className="text-[9px] text-[var(--text-4)]">میانبر جست‌وجو: Ctrl + K</span></div>
          <div className="mt-5 flex items-center gap-3"><button onClick={onExplore} className="hero-cta px-5 py-2.5 text-xs font-bold">ورود به نقشه بازار</button><button onClick={onLearn} className="rounded-xl border border-[var(--border-strong)] px-5 py-2.5 text-xs text-[var(--text-2)]">آموزش سریع اختیار</button></div>
          <div className="mt-10 grid max-w-xl grid-cols-3 gap-2">
            <HeroMetric label="قرارداد فعال" value={active} /><HeroMetric label="کل بازار" value={quotes.length} /><HeroMetric label="کل آرشیو" value={instruments.length} />
          </div>
        </motion.div>

        <motion.div initial={{ opacity: 0, x: -24 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: .12 }} className="market-console">
          <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3"><div><span className="kicker">بازار امروز</span><b className="mt-1 block text-sm">قیمت‌هایی که الان از دیده‌بان می‌آیند</b></div><button disabled={refresh.isPending} onClick={() => refresh.mutate()} className="refresh-button">{refresh.isPending ? 'در حال دریافت…' : '↻ تازه‌سازی'}</button></div>
          <div className="risk-landscape" aria-label="نمای شماتیک رابطه فرصت و ریسک">
            <span className="risk-tag safe">ریسک کنترل‌شده</span>
            <span className="risk-tag reward">فرصت رشد</span>
            <span className="risk-tag danger">فشار زمانی</span>
            <div className="risk-curve" />
            <i className="risk-node safe" /><i className="risk-node reward" /><i className="risk-node danger" />
          </div>
          <div className="grid grid-cols-2 gap-px bg-[var(--border)] sm:grid-cols-4">
            {liquid.slice(0, 4).map((q) => <PulseCard key={q.ins_code} symbol={q.symbol} price={q.last_price} yesterday={q.yesterday_price} />)}
          </div>
          <div className="p-4">
            <div className="mb-3 flex items-center justify-between"><span className="kicker">بیشترین رشد</span><span className="font-mono text-[9px] text-[var(--text-4)]">TSETMC LIVE</span></div>
            <div className="space-y-2">{gainers.map((q, i) => { const pct=(q.last_price/q.yesterday_price-1)*100; return <div key={q.ins_code} className="grid grid-cols-[26px_1fr_auto_auto] items-center gap-3 rounded-lg px-2 py-2 hover:bg-[var(--surface-2)]"><span className="font-mono text-xs text-[var(--text-4)]">{faNum(i+1).padStart(2, '۰')}</span><div><b className="text-sm">{faDigits(q.symbol)}</b><small className="mr-2 text-[10px] text-[var(--text-4)]">P/E {q.pe != null ? faNum(q.pe, 1) : '—'}</small></div><span className="numeric-value font-mono text-sm font-semibold">{faNum(q.last_price)}</span><span className="numeric-value rounded-md bg-[var(--pos-soft)] px-2 py-1 font-mono text-xs text-[var(--pos)]">+{faNum(pct, 1)}٪</span></div>})}</div>
          </div>
        </motion.div>
      </div>
    </section>

    <section className="px-5 pb-10 md:px-10 lg:px-14"><div className="feature-rail"><Feature n="۰۱" title="سهم حرکت کرد، اختیار نه؟" text="بازده هر دو را کنار هم ببینید و بفهمید اختلاف از نقدشوندگی است یا قیمت‌گذاری."/><Feature n="۰۲" title="قیمت بازار با مدل نمی‌خواند؟" text="قیمت نظری، نوسان ضمنی و یونانی‌ها همان‌جا هستند؛ لازم نیست بین چند ابزار جابه‌جا شوید."/><Feature n="۰۳" title="ریسک روی یک دارایی جمع شده؟" text="وزن واقعی موقعیت‌ها و سهم هر دارایی از کل پورتفولیو مشخص است."/></div></section>

    <section className="px-5 pb-10 md:px-10 lg:px-14">
      <div className="mb-4"><span className="kicker">کارهای روزمره</span><h2 className="mt-2 text-xl font-black">کمتر بین صفحه‌ها بگردید</h2></div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"><WorkspaceCard n="۰۱" title="کشف قرارداد" text="جست‌وجو بین نماد، دارایی پایه و سررسید"/><WorkspaceCard n="۰۲" title="سنجش ارزش" text="مقایسه بلک‌شولز، مدل دوجمله‌ای و قیمت بازار"/><WorkspaceCard n="۰۳" title="انتخاب سناریو" text="رتبه‌بندی استراتژی‌ها با توضیح ریسک"/><WorkspaceCard n="۰۴" title="کنترل سرمایه" text="وزن هدف، تمرکز و سررسیدهای نزدیک"/></div>
    </section>

    <section className="px-5 pb-12 md:px-10 lg:px-14">
      <div className="mb-6 text-center"><span className="kicker">ترتیب کار</span><h2 className="mt-2 text-xl font-black">از پیدا کردن قرارداد تا کنترل ریسک</h2></div>
      <div className="analysis-timeline">
        <TimelineStep n="۱" title="دارایی را پیدا کنید" text="با نام نماد، دارایی پایه یا کد بورسی" />
        <TimelineStep n="۲" title="زنجیره را بخوانید" text="قیمت اعمال، سررسید و عمق سفارش‌ها" />
        <TimelineStep n="۳" title="ارزش را بسنجید" text="مدل‌های قیمت‌گذاری، یونانی‌ها و واگرایی" />
        <TimelineStep n="۴" title="ریسک را بچینید" text="سود و زیان، وزن هدف و تمرکز سرمایه" />
      </div>
    </section>

    <section className="px-5 pb-12 md:px-10 lg:px-14"><PayoffSandbox /></section>

    <section className="trust-band mx-5 mb-14 md:mx-10 lg:mx-14">
      <div><span className="kicker">وضعیت داده</span><h2 className="mt-2 text-xl font-black">اگر داده‌ای نباشد، صریح می‌گوییم نیست</h2><p className="mt-2 text-[11px] leading-6 text-[var(--text-3)]">زمان آخرین دریافت و نتیجه بررسی فایل‌ها کنار هر قرارداد مشخص است.</p></div>
      <TrustMetric value={instruments.length} label="قرارداد ثبت‌شده" />
      <TrustMetric value={new Set(instruments.map((i) => i.underlying).filter(Boolean)).size} label="دارایی پایه" />
      <TrustMetric value={active} label="قرارداد فعال" />
    </section>

    <section className="px-5 pb-14 md:px-10 lg:px-14">
      <div className="insight-band">
        <div><span className="kicker">قبل از ثبت معامله</span><h2 className="mt-2 text-2xl font-black">این سه مورد را یک‌بار چک کنید</h2><p className="mt-3 max-w-lg text-xs leading-7 text-[var(--text-3)]">تصمیم با شماست. این صفحه فقط عددهایی را که معمولاً پراکنده‌اند، کنار هم می‌گذارد.</p></div>
        <div className="decision-grid"><Decision n="۱" title="الان چه خبر است؟" text="قیمت، حجم، دفتر سفارش و حرکت دارایی پایه"/><Decision n="۲" title="قرارداد چقدر می‌ارزد؟" text="قیمت نظری، IV، دلتا، تتا و فاصله تا سررسید"/><Decision n="۳" title="اگر اشتباه کنم چه؟" text="سناریوی سود و زیان، وزن هدف و تمرکز پورتفولیو"/></div>
      </div>
    </section>

    <footer className="site-footer px-5 py-8 md:px-10 lg:px-14"><div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between"><div><b className="heading-brand text-lg">اختیار</b><p className="mt-1 text-[10px] text-[var(--text-4)]">ابزار تحلیل است، نه توصیه خرید و فروش. تصمیم نهایی و مدیریت ریسک با شماست.</p></div><div className="flex flex-wrap gap-5 text-[10px] text-[var(--text-3)]"><button onClick={onExplore}>نمای بازار</button><button onClick={() => onSearch('')}>جست‌وجوی قرارداد</button><span>داده بازار: TSETMC</span></div></div></footer>
  </div>
}

function HeroMetric({label,value}:{label:string;value:number}) { return <div className="min-w-0 border-r border-[var(--border)] pr-3 first:border-0 first:pr-0"><b className="numeric-value block font-mono text-2xl font-extrabold leading-tight text-[var(--text-1)] md:text-3xl">{faNum(value)}</b><span className="mt-1.5 block text-[11px] text-[var(--text-3)]">{label}</span></div> }
function PulseCard({symbol,price,yesterday}:{symbol:string;price:number;yesterday:number}) { const pct=yesterday?(price/yesterday-1)*100:0; return <div className="bg-[var(--surface-1)] p-3"><span className="text-[11px] text-[var(--text-3)]">{faDigits(symbol)}</span><b className="numeric-value mt-2 block font-mono text-base font-bold">{faNum(price)}</b><small className="numeric-value mt-1 block font-mono text-xs" style={{color:pct>=0?'var(--pos)':'var(--neg)'}}>{pct>=0?'+':''}{faNum(pct,1)}٪</small></div> }
function Feature({n,title,text}:{n:string;title:string;text:string}) { return <div className="feature-cell"><span className="font-mono text-xs font-bold text-[var(--accent)]">{faDigits(n)}</span><b className="mt-4 block text-base">{title}</b><p className="mt-2 text-[11px] leading-6 text-[var(--text-3)]">{text}</p></div> }
function Decision({n,title,text}:{n:string;title:string;text:string}) { return <div className="decision-card"><span>{faDigits(n)}</span><div><b>{title}</b><p>{text}</p></div></div> }
function WorkspaceCard({n,title,text}:{n:string;title:string;text:string}) { return <div className="glass rounded-2xl p-4"><span className="font-mono text-xs font-bold text-[var(--accent)]">{faDigits(n)}</span><b className="mt-5 block text-sm">{title}</b><p className="mt-2 text-[10px] leading-5 text-[var(--text-3)]">{text}</p></div> }
function TimelineStep({n,title,text}:{n:string;title:string;text:string}) { return <div className="timeline-step"><span>{faDigits(n)}</span><b>{title}</b><p>{text}</p></div> }
function TrustMetric({value,label}:{value:number;label:string}) { return <div className="trust-metric"><b>{faNum(value)}</b><span>{label}</span></div> }

function PayoffSandbox() {
  const [kind,setKind]=useState<'call'|'put'>('call'); const [spot,setSpot]=useState(1200); const [strike,setStrike]=useState(1000); const premium=90
  const low=600,high=1600; const points=Array.from({length:41},(_,i)=>{const price=low+(high-low)*i/40; const intrinsic=kind==='call'?Math.max(price-strike,0):Math.max(strike-price,0); return {price,pnl:intrinsic-premium}})
  const min=Math.min(...points.map(p=>p.pnl)),max=Math.max(...points.map(p=>p.pnl)); const xy=(p:{price:number;pnl:number})=>`${((p.price-low)/(high-low))*100},${88-((p.pnl-min)/(max-min||1))*72}`
  const current=kind==='call'?Math.max(spot-strike,0)-premium:Math.max(strike-spot,0)-premium
  return <div className="payoff-lab"><div><span className="kicker">آزمایشگاه سریع اختیار</span><h2>با قیمت اعمال بازی کنید؛ شکل ریسک را ببینید</h2><p>این نمونه آموزشی، سود و زیان خرید اختیار در سررسید را قبل از درنظرگرفتن هزینه معامله نشان می‌دهد.</p><div className="lab-toggle"><button onClick={()=>setKind('call')} className={kind==='call'?'active':''}>اختیار خرید</button><button onClick={()=>setKind('put')} className={kind==='put'?'active put':''}>اختیار فروش</button></div><label>قیمت دارایی پایه <b>{faNum(spot)}</b><input type="range" min="600" max="1600" step="25" value={spot} onChange={e=>setSpot(+e.target.value)} /></label><label>قیمت اعمال <b>{faNum(strike)}</b><input type="range" min="700" max="1500" step="50" value={strike} onChange={e=>setStrike(+e.target.value)} /></label></div><div className="lab-chart"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-label="نمودار سود و زیان"><line x1="0" x2="100" y1="72" y2="72"/><polyline points={points.map(xy).join(' ')} /></svg><div><span>سود و زیان در قیمت فعلی</span><b style={{color:current>=0?'var(--pos)':'var(--neg)'}}>{current>=0?'+':''}{faNum(current)} ریال</b><small>پریمیوم فرضی: {faNum(premium)} ریال</small></div></div></div>
}
