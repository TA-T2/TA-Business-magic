import { motion } from 'framer-motion'
import { usePricing } from '../../hooks/useApi'
import { Skeleton } from '../ui/Skeleton'
import { PayoffDiagram } from './PayoffDiagram'
import { faNum } from '../../lib/format'
import type { Instrument } from '../../types'

export function GreeksPanel({ inst }: { inst: Instrument }) {
  const { data, isLoading, isError } = usePricing(inst.ins_code)

  if (isLoading) {
    return (
      <div className="glass glass-top-accent rounded-2xl p-4">
        <Skeleton className="h-28 w-full" />
      </div>
    )
  }

  if (isError || !data) {
    return (
      <div className="glass rounded-2xl p-6 text-center text-[12px] text-[var(--text-4)]">
        برای این قرارداد هنوز ورودی معتبر قیمت‌گذاری نداریم؛ قیمت اختیار، دارایی پایه یا قیمت اعمال در منبع رسمی ناقص است.
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-4">
      <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="glass glass-top-accent rounded-2xl p-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="kicker">مدل بلک-شولز (نظری)</span>
          <span className="font-mono text-[10px] text-[var(--text-4)]">
            {data.data_source === 'live' ? 'داده زنده' : `بازسازی تاریخی ${data.valuation_date ?? ''}`} · نرخ بدون ریسک {faNum(data.risk_free_rate * 100)}٪ · {faNum(data.days_to_expiry)} روز تا سررسید
          </span>
        </div>

        <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
            <Stat label="قیمت نظری" value={faNum(data.theoretical_price)} color="var(--accent)" />
            <Stat label="درخت دوجمله‌ای" value={faNum(data.binomial_price)} color="var(--violet)" />
            <Stat label="قیمت بازار" value={faNum(data.market_price)} />
            <Stat label="IV" value={data.implied_vol ? `${faNum(data.implied_vol * 100)}٪` : '—'} color="var(--accent-2)" />
            <Stat label="Delta" value={faNum(data.delta, 3)} />
            <Stat label="Gamma" value={data.gamma != null ? data.gamma.toExponential(2) : '—'} />
            <Stat label="Theta/روز" value={faNum(data.theta)} color="var(--neg)" />
            <Stat label="Vega" value={faNum(data.vega)} />
            <Stat label="Rho" value={faNum(data.rho)} />
        </div>
        {data.note && <p className="mt-3 rounded-lg bg-[var(--accent-2-soft)] px-3 py-2 text-[10px] text-[var(--text-3)]">{data.note}</p>}
      </motion.div>

      {!!data.strategies?.length && (
        <section className="glass rounded-2xl p-4">
          <div className="mb-3"><span className="kicker">سناریوهای مناسب این قرارداد</span><p className="mt-1 text-[10px] leading-5 text-[var(--text-4)]">امتیازها از وضعیت فعلی قیمت اعمال، زمان باقی‌مانده و نوسان ضمنی ساخته شده‌اند؛ توصیه خرید یا فروش نیستند.</p></div>
          <div className="grid gap-3 md:grid-cols-3">
            {data.strategies.map((strategy, index) => (
              <article key={strategy.key} className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-3">
                <div className="flex items-center justify-between gap-2"><span className="text-xs font-bold text-[var(--text-1)]">{strategy.title}</span><b className="font-mono text-sm text-[var(--accent)]">{faNum(strategy.score)}<small className="text-[9px] text-[var(--text-4)]">/۱۰۰</small></b></div>
                <div className="my-2 h-1 overflow-hidden rounded-full bg-[var(--surface-3)]"><i className="block h-full rounded-full bg-[var(--accent)]" style={{ width: `${strategy.score}%` }} /></div>
                <p className="text-[10px] leading-5 text-[var(--text-3)]">{strategy.reason}</p>
                <div className="mt-2 flex justify-between text-[9px] text-[var(--text-4)]"><span>رتبه {faNum(index + 1)}</span><span>ریسک {strategy.risk}</span></div>
              </article>
            ))}
          </div>
        </section>
      )}

      {data.spot > 0 && data.strike > 0 && (
        <PayoffDiagram
          spot={data.spot}
          strike={data.strike}
          premium={data.market_price}
          contractType={inst.contract_type}
          lotSize={inst.lot_size || 1000}
        />
      )}
    </div>
  )
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="text-center">
      <div className="mb-1 text-[10px] text-[var(--text-4)]">{label}</div>
      <div className="font-mono text-sm font-semibold" style={{ color: color ?? 'var(--text-1)' }}>
        {value}
      </div>
    </div>
  )
}
