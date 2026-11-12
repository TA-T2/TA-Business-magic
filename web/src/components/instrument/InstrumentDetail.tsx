import { useState } from 'react'
import { motion } from 'framer-motion'
import type { Instrument } from '../../types'
import { useCandles, useTickDates, useTicksForDate } from '../../hooks/useApi'
import { CandleChart } from '../charts/CandleChart'
import { TickChart } from '../charts/TickChart'
import { OptionChain } from '../chain/OptionChain'
import { Skeleton } from '../ui/Skeleton'
import { faDate, faNum, timeOfDay } from '../../lib/format'

type Tab = 'chart' | 'chain' | 'quality'
type Resolution = '1D' | '1W' | '1M'

export function InstrumentDetail({ inst, instruments, onSelect }: { inst: Instrument; instruments: Instrument[]; onSelect: (i: Instrument) => void }) {
  const [tab, setTab] = useState<Tab>('chart')
  const [resolution, setResolution] = useState<Resolution>('1D')
  const [dateInt, setDateInt] = useState<number | undefined>(undefined)

  const { data: candles, isLoading: candlesLoading } = useCandles(inst.ins_code, resolution)
  const { data: dates } = useTickDates(inst.ins_code)
  const activeDate = dateInt ?? dates?.clean_dates?.[dates.clean_dates.length - 1] ?? dates?.raw_dates?.[dates.raw_dates.length - 1]
  const { data: ticks, isLoading: ticksLoading } = useTicksForDate(inst.ins_code, activeDate)

  const isCall = inst.contract_type === 'call'
  const lastCandle = candles?.[candles.length - 1]
  const prevCandle = candles && candles.length > 1 ? candles[candles.length - 2] : undefined
  const chg = lastCandle && prevCandle ? lastCandle.close - prevCandle.close : 0
  const pct = lastCandle && prevCandle && prevCandle.close ? (chg / prevCandle.close) * 100 : 0

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <motion.div
        key={inst.ins_code}
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-shrink-0 flex-wrap items-center gap-4 border-b border-[var(--border)] bg-[var(--bg-elevated)] px-5 py-3"
      >
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-bold text-[var(--text-1)]">{inst.name}</h1>
            <span
              className="rounded px-2 py-0.5 text-[10px] font-bold tracking-wide"
              style={{ background: isCall ? 'var(--call-soft)' : 'var(--put-soft)', color: isCall ? 'var(--call)' : 'var(--put)' }}
            >
              {isCall ? 'CALL — اختیار خرید' : 'PUT — اختیار فروش'}
            </span>
          </div>
          <div className="font-mono text-[11px] text-[var(--text-3)]">
            insCode: {inst.ins_code} · Strike: {faNum(inst.strike)} · سررسید: {faDate(inst.expiry_date)} · اندازه: {faNum(inst.lot_size)}
          </div>
        </div>

        {lastCandle && (
          <div className="mr-auto flex gap-5">
            <Stat label="باز" value={faNum(lastCandle.open)} />
            <Stat label="بالا" value={faNum(lastCandle.high)} color="var(--pos)" />
            <Stat label="پایین" value={faNum(lastCandle.low)} color="var(--neg)" />
            <Stat label="بسته" value={faNum(lastCandle.close)} color={chg >= 0 ? 'var(--pos)' : 'var(--neg)'} />
            <Stat label="تغییر" value={`${chg >= 0 ? '+' : ''}${pct.toFixed(2)}٪`} color={chg >= 0 ? 'var(--pos)' : 'var(--neg)'} />
          </div>
        )}
      </motion.div>

      <div className="flex flex-shrink-0 gap-1 border-b border-[var(--border)] bg-[var(--bg-elevated)] px-5">
        {(['chart', 'chain', 'quality'] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className="relative px-3 py-2.5 text-xs font-medium transition-colors"
            style={{ color: tab === t ? 'var(--accent)' : 'var(--text-3)' }}
          >
            {t === 'chart' ? 'نمودار' : t === 'chain' ? 'زنجیره اختیار' : 'کیفیت داده'}
            {tab === t && (
              <motion.div layoutId="tab-underline" className="absolute inset-x-0 bottom-0 h-0.5" style={{ background: 'var(--accent)' }} />
            )}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto">
        {tab === 'chart' && (
          <div className="flex flex-col gap-4 p-4">
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)]">
              <div className="flex items-center justify-between border-b border-[var(--border)] px-3 py-2">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-3)]">کندل OHLCV</span>
                <div className="flex gap-1">
                  {(['1D', '1W', '1M'] as Resolution[]).map((r) => (
                    <button
                      key={r}
                      onClick={() => setResolution(r)}
                      className="rounded px-2.5 py-1 font-mono text-[11px] transition-colors"
                      style={{
                        background: resolution === r ? 'var(--surface-3)' : 'transparent',
                        color: resolution === r ? 'var(--accent)' : 'var(--text-3)',
                        border: `1px solid ${resolution === r ? 'var(--accent)' : 'var(--border)'}`,
                      }}
                    >
                      {r === '1D' ? 'روزانه' : r === '1W' ? 'هفتگی' : 'ماهانه'}
                    </button>
                  ))}
                </div>
              </div>
              <div className="h-80 p-2">
                {candlesLoading ? (
                  <Skeleton className="h-full w-full" />
                ) : candles?.length ? (
                  <CandleChart data={candles} />
                ) : (
                  <EmptyChart text="داده کندل موجود نیست" />
                )}
              </div>
            </div>

            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)]">
              <div className="flex items-center justify-between border-b border-[var(--border)] px-3 py-2">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-3)]">تیک‌های روز</span>
                <select
                  value={activeDate ?? ''}
                  onChange={(e) => setDateInt(Number(e.target.value))}
                  className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1 font-mono text-[11px] text-[var(--text-1)] outline-none"
                >
                  {(dates?.clean_dates?.length ? dates.clean_dates : dates?.raw_dates ?? [])
                    .slice()
                    .reverse()
                    .map((d) => (
                      <option key={d} value={d}>
                        {faDate(d)}
                      </option>
                    ))}
                </select>
              </div>
              <div className="h-40 p-2">
                {ticksLoading ? <Skeleton className="h-full w-full" /> : ticks?.length ? <TickChart data={ticks} /> : <EmptyChart text="داده تیک موجود نیست" />}
              </div>
              <div className="max-h-48 overflow-auto border-t border-[var(--border)]">
                <table className="w-full font-mono text-xs">
                  <thead className="sticky top-0 bg-[var(--surface-2)] text-[10px] text-[var(--text-3)]">
                    <tr>
                      <th className="py-1.5">زمان</th>
                      <th className="py-1.5">قیمت (ریال)</th>
                      <th className="py-1.5">حجم</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ticks?.length ? (
                      ticks.map((t, idx) => (
                        <tr key={idx} className="text-center hover:bg-[var(--surface-2)]">
                          <td className="py-1 text-[var(--text-3)]">{timeOfDay(t.ts_tehran)}</td>
                          <td className="py-1 font-medium text-[var(--text-1)]">{faNum(t.price)}</td>
                          <td className="py-1" style={{ color: 'var(--accent-2)' }}>
                            {faNum(t.volume)}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={3} className="py-6 text-center text-[var(--text-4)]">
                          معامله‌ای ثبت نشده
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {tab === 'chain' && <OptionChain instruments={instruments} underlying={inst.underlying} onSelect={onSelect} />}

        {tab === 'quality' && <QualityPanel inst={inst} raw={dates?.raw_count ?? 0} clean={dates?.clean_count ?? 0} />}
      </div>
    </div>
  )
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="text-center">
      <div className="text-[10px] text-[var(--text-4)]">{label}</div>
      <div className="font-mono text-[13px] font-medium" style={{ color: color ?? 'var(--text-2)' }}>
        {value}
      </div>
    </div>
  )
}

function EmptyChart({ text }: { text: string }) {
  return <div className="flex h-full items-center justify-center text-xs text-[var(--text-4)]">{text}</div>
}

function QualityPanel({ inst, raw, clean }: { inst: Instrument; raw: number; clean: number }) {
  const rate = raw ? Math.round((clean / raw) * 100) : 0
  return (
    <div className="p-5">
      <div className="mb-5 grid grid-cols-3 gap-3">
        <QCard label="روزهای raw" value={faNum(raw)} color="var(--accent-2)" />
        <QCard label="روزهای clean" value={faNum(clean)} color="var(--accent)" />
        <QCard label="نرخ موفقیت" value={`${rate}٪`} />
      </div>
      <pre className="whitespace-pre-wrap rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-4 font-mono text-xs leading-7 text-[var(--text-2)]">
        {`ins_code:       ${inst.ins_code}
نام:            ${inst.name}
دارایی پایه:    ${inst.underlying || '—'}
نوع:            ${inst.contract_type}
Strike:         ${inst.strike || '—'}
سررسید:         ${faDate(inst.expiry_date)}
اندازه قرارداد: ${inst.lot_size}

روزهای raw:     ${raw}
روزهای clean:   ${clean}
نرخ تبدیل:      ${rate}٪`}
      </pre>
    </div>
  )
}

function QCard({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-3.5">
      <div className="mb-1.5 text-[11px] text-[var(--text-3)]">{label}</div>
      <div className="font-mono text-xl font-semibold" style={{ color: color ?? 'var(--text-1)' }}>
        {value}
      </div>
    </div>
  )
}
