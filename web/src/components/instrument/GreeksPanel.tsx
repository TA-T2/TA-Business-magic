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
            {data.data_source === 'live' ? 'داده زنده' : `بازسازی تاریخی ${data.valuation_date ?? ''}`} · r = {(data.risk_free_rate * 100).toFixed(0)}٪ · T = {data.days_to_expiry} روز
          </span>
        </div>

        <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
            <Stat label="قیمت نظری" value={faNum(data.theoretical_price)} color="var(--accent)" />
            <Stat label="قیمت بازار" value={faNum(data.market_price)} />
            <Stat label="IV" value={data.implied_vol ? `${(data.implied_vol * 100).toFixed(0)}٪` : '—'} color="var(--accent-2)" />
            <Stat label="Delta" value={faNum(data.delta, 3)} />
            <Stat label="Gamma" value={data.gamma != null ? data.gamma.toExponential(2) : '—'} />
            <Stat label="Theta/روز" value={faNum(data.theta)} color="var(--neg)" />
            <Stat label="Vega" value={faNum(data.vega)} />
            <Stat label="Rho" value={faNum(data.rho)} />
        </div>
        {data.note && <p className="mt-3 rounded-lg bg-[var(--accent-2-soft)] px-3 py-2 text-[10px] text-[var(--text-3)]">{data.note}</p>}
      </motion.div>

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
