import { useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import type { Instrument } from '../../types'
import { useCandles, useLiveQuote, useQuality, useRefreshInstrument, useTickDates, useTicksForDate } from '../../hooks/useApi'
import { CandleChart } from '../charts/CandleChart'
import { RelativePerformanceChart } from '../charts/RelativePerformanceChart'
import { TickChart } from '../charts/TickChart'
import { OptionChain } from '../chain/OptionChain'
import { DivergenceCard } from './DivergenceCard'
import { GreeksPanel } from './GreeksPanel'
import { Skeleton } from '../ui/Skeleton'
import { faDate, faDigits, faNum, timeOfDay } from '../../lib/format'

type Tab = 'chart' | 'chain' | 'greeks' | 'quality'
type Resolution = '1D' | '1W' | '1M'

export function InstrumentDetail({ inst, instruments, onSelect }: { inst: Instrument; instruments: Instrument[]; onSelect: (i: Instrument) => void }) {
  const [tab, setTab] = useState<Tab>('chart')
  const [resolution, setResolution] = useState<Resolution>('1D')
  const [dateInt, setDateInt] = useState<number | undefined>(undefined)

  const { data: candles, isLoading: candlesLoading } = useCandles(inst.ins_code, resolution)
  const { data: live } = useLiveQuote(inst.ins_code)
  const refresh = useRefreshInstrument(inst.ins_code)
  const { data: quality } = useQuality(inst.ins_code)
  const { data: dates } = useTickDates(inst.ins_code)
  const activeDate = dateInt ?? dates?.clean_dates?.[dates.clean_dates.length - 1] ?? dates?.raw_dates?.[dates.raw_dates.length - 1]
  const { data: ticks, isLoading: ticksLoading } = useTicksForDate(inst.ins_code, activeDate)

  const isCall = inst.contract_type === 'call'
  const lastCandle = candles?.[candles.length - 1]
  const prevCandle = candles && candles.length > 1 ? candles[candles.length - 2] : undefined
  const chg = lastCandle && prevCandle ? lastCandle.close - prevCandle.close : 0
  const pct = lastCandle && prevCandle && prevCandle.close ? (chg / prevCandle.close) * 100 : 0
  const chartPulse = useMemo(() => {
    if (!candles?.length) return null
    const window = candles.slice(-20)
    const first = window[0]
    const last = window[window.length - 1]
    const periodReturn = first.close ? (last.close / first.close - 1) * 100 : 0
    const average = window.reduce((sum, row) => sum + row.close, 0) / window.length
    const averageVolume = window.reduce((sum, row) => sum + row.volume, 0) / window.length
    const ranges = window.filter((row) => row.close > 0).map((row) => (row.high - row.low) / row.close * 100)
    const averageRange = ranges.length ? ranges.reduce((a, b) => a + b, 0) / ranges.length : 0
    return {
      periodReturn,
      distanceFromAverage: average ? (last.close / average - 1) * 100 : 0,
      averageVolume,
      averageRange,
      sessions: window.length,
    }
  }, [candles])

  return (
    <div className="instrument-detail flex h-full flex-col overflow-hidden">
      <motion.div
        key={inst.ins_code}
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        className="instrument-head glass relative flex flex-shrink-0 flex-wrap items-center gap-4 border-b px-3 py-3 sm:px-6 sm:py-4"
      >
        <div
          className="absolute inset-x-0 top-0 h-[2px]"
          style={{ background: `linear-gradient(90deg, transparent, ${isCall ? 'var(--call)' : 'var(--put)'}, transparent)` }}
        />
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="heading-display text-xl">{faDigits(inst.name)}</h1>
            <span
              className="rounded-full px-2.5 py-1 text-[10px] font-bold tracking-wide"
              style={{ background: isCall ? 'var(--call-soft)' : 'var(--put-soft)', color: isCall ? 'var(--call)' : 'var(--put)' }}
            >
              {isCall ? 'CALL · اختیار خرید' : 'PUT · اختیار فروش'}
            </span>
          </div>
          <div className="mt-1 font-mono text-[11px] text-[var(--text-3)]">
            insCode: {inst.ins_code} · Strike: {faNum(inst.strike)} · سررسید: {faDate(inst.expiry_date)} · اندازه: {faNum(inst.lot_size)}
          </div>
        </div>

        <button onClick={() => refresh.mutate()} disabled={refresh.isPending} className="mr-auto rounded-xl border border-[var(--border-strong)] bg-[var(--accent-soft)] px-4 py-2 text-[11px] font-semibold text-[var(--accent)] transition hover:border-[var(--accent)] disabled:opacity-60">
          {refresh.isPending ? 'در صف دریافت…' : '↻ به‌روزرسانی قرارداد'}
        </button>

        {lastCandle && (
          <div className="instrument-stats flex gap-4 sm:gap-6">
            <Stat label="باز" value={faNum(lastCandle.open)} />
            <Stat label="بالا" value={faNum(lastCandle.high)} color="var(--pos)" />
            <Stat label="پایین" value={faNum(lastCandle.low)} color="var(--neg)" />
            <Stat label="بسته" value={faNum(lastCandle.close)} color={chg >= 0 ? 'var(--pos)' : 'var(--neg)'} />
            <Stat label="تغییر" value={`${chg >= 0 ? '+' : ''}${faNum(pct, 2)}٪`} color={chg >= 0 ? 'var(--pos)' : 'var(--neg)'} />
          </div>
        )}
        {!lastCandle && live && <div className="instrument-stats flex gap-4 sm:gap-5"><Stat label="قیمت زنده" value={faNum(live.last_price || live.close_price)} color="var(--accent)" /><Stat label="دارایی پایه" value={faNum(live.underlying_price)} /><Stat label="حجم" value={faNum(live.volume)} /></div>}
      </motion.div>

      <div className="instrument-tabs nav-scroller flex flex-shrink-0 gap-1 overflow-x-auto border-b border-[var(--border)] px-2 sm:px-6" style={{ background: 'var(--bg-elevated)' }}>
        {(['chart', 'chain', 'greeks', 'quality'] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className="relative px-3.5 py-3 text-xs font-medium transition-colors"
            style={{ color: tab === t ? 'var(--accent)' : 'var(--text-3)' }}
          >
            {t === 'chart' ? 'نمودار' : t === 'chain' ? 'زنجیره اختیار' : t === 'greeks' ? 'گرین‌ها و پرایسینگ' : 'کیفیت داده'}
            {tab === t && (
              <motion.div layoutId="tab-underline" className="absolute inset-x-0 bottom-0 h-0.5 rounded-full" style={{ background: 'var(--accent)', boxShadow: '0 0 10px var(--accent)' }} />
            )}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto">
        {tab === 'chart' && (
          <div className="flex flex-col gap-4 p-3 sm:p-5">
            <DivergenceCard insCode={inst.ins_code} />
            {inst.underlying && <RelativePerformanceChart insCode={inst.ins_code} underlying={inst.underlying} />}

            {chartPulse && (
              <div className="chart-pulse-grid">
                <PulseMetric label={`بازده ${faNum(chartPulse.sessions)} کندل اخیر`} value={`${chartPulse.periodReturn >= 0 ? '+' : ''}${faNum(chartPulse.periodReturn, 1)}٪`} tone={chartPulse.periodReturn >= 0 ? 'var(--pos)' : 'var(--neg)'} hint="حرکت قیمت در بازه انتخاب‌شده" />
                <PulseMetric label="فاصله از میانگین" value={`${chartPulse.distanceFromAverage >= 0 ? '+' : ''}${faNum(chartPulse.distanceFromAverage, 1)}٪`} tone={Math.abs(chartPulse.distanceFromAverage) > 15 ? 'var(--warn)' : 'var(--accent)'} hint="فاصله قیمت از میانگین همین بازه" />
                <PulseMetric label="دامنه نوسان معمول" value={`${faNum(chartPulse.averageRange, 1)}٪`} hint="میانگین فاصله سقف تا کف هر کندل" />
                <PulseMetric label="میانگین حجم" value={faNum(chartPulse.averageVolume, 0)} hint="برای سنجش کیفیت نقدشوندگی" />
              </div>
            )}

            <div className="glass overflow-hidden rounded-2xl">
              <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3">
                <span className="kicker">کندل OHLCV</span>
                <div className="flex gap-1">
                  {(['1D', '1W', '1M'] as Resolution[]).map((r) => (
                    <button
                      key={r}
                      onClick={() => setResolution(r)}
                      className="rounded-lg px-3 py-1.5 font-mono text-[11px] transition-all"
                      style={{
                        background: resolution === r ? 'var(--accent-soft)' : 'transparent',
                        color: resolution === r ? 'var(--accent)' : 'var(--text-3)',
                        border: `1px solid ${resolution === r ? 'var(--accent)' : 'var(--border)'}`,
                      }}
                    >
                      {r === '1D' ? 'روزانه' : r === '1W' ? 'هفتگی' : 'ماهانه'}
                    </button>
                  ))}
                </div>
              </div>
              <div className="chart-canvas h-[26rem] p-2">
                {candlesLoading ? (
                  <Skeleton className="h-full w-full" />
                ) : candles?.length ? (
                  <CandleChart data={candles} />
                ) : (
                  <EmptyChart
                    icon="◈"
                    title={quality?.daily_status === 'no_reported_trades' ? 'برای این قرارداد معامله‌ای ثبت نشده' : quality?.daily_status === 'corrupt' ? 'فایل تاریخچه نیازمند بازسازی است' : 'تاریخچه هنوز دریافت نشده'}
                    subtitle={quality?.daily_status === 'no_reported_trades' ? 'این وضعیت از پاسخ رسمی TSETMC تأیید شده و به‌معنای خرابی نمودار نیست.' : 'با دریافت مجدد، تاریخچه رسمی این قرارداد بررسی و ذخیره می‌شود.'}
                    actionLabel={refresh.isPending ? 'در حال ثبت درخواست…' : 'بررسی دوباره در TSETMC'}
                    onAction={() => refresh.mutate()}
                  />
                )}
              </div>
            </div>

            <div className="glass overflow-hidden rounded-2xl">
              <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3">
                <span className="kicker">تیک‌های روز</span>
                <select
                  value={activeDate ?? ''}
                  onChange={(e) => setDateInt(Number(e.target.value))}
                  className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5 font-mono text-[11px] text-[var(--text-1)] outline-none"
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
              <div className="h-64 p-2">
                {ticksLoading ? (
                  <Skeleton className="h-full w-full" />
                ) : ticks?.length ? (
                  <TickChart data={ticks} />
                ) : (
                  <EmptyChart icon="∿" title="جزئیات معاملات این روز در دسترس نیست" subtitle="کندل رسمی این روز موجود است، اما TSETMC ریز معامله‌ها را برنگردانده است. همگام‌سازی در پس‌زمینه دوباره بررسی می‌کند." />
                )}
              </div>
              <div className="max-h-48 overflow-auto border-t border-[var(--border)]">
                <table className="w-full font-mono text-xs">
                  <thead className="sticky top-0 text-[10px] text-[var(--text-3)]" style={{ background: 'var(--surface-2)' }}>
                    <tr>
                      <th className="py-2">زمان</th>
                      <th className="py-2">قیمت (ریال)</th>
                      <th className="py-2">حجم</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ticks?.length ? (
                      ticks.map((t, idx) => (
                        <tr key={idx} className="text-center transition-colors hover:bg-[var(--surface-2)]">
                          <td className="py-1.5 text-[var(--text-3)]">{timeOfDay(t.ts_tehran)}</td>
                          <td className="py-1.5 font-medium text-[var(--text-1)]">{faNum(t.price)}</td>
                          <td className="py-1.5" style={{ color: 'var(--accent-2)' }}>
                            {faNum(t.volume)}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={3} className="py-8 text-center text-[var(--text-4)]">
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

        {tab === 'greeks' && (
          <div className="p-5">
            <GreeksPanel inst={inst} />
          </div>
        )}

        {tab === 'quality' && <QualityPanel inst={inst} raw={dates?.raw_count ?? 0} clean={dates?.clean_count ?? 0} dailyDays={quality?.daily_traded_days ?? 0} dailyStatus={quality?.daily_status} tickExpected={quality?.tick_expected_days ?? 0} tickAudited={quality?.tick_audited_days ?? 0} tickCoverage={quality?.tick_coverage_pct ?? 0} />}
      </div>
    </div>
  )
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="text-center">
      <div className="text-[10px] text-[var(--text-4)]">{label}</div>
      <div className="font-mono text-[13.5px] font-semibold" style={{ color: color ?? 'var(--text-2)' }}>
        {value}
      </div>
    </div>
  )
}

function PulseMetric({ label, value, hint, tone }: { label: string; value: string; hint: string; tone?: string }) {
  return <div className="pulse-metric"><span>{label}</span><b style={{ color: tone ?? 'var(--text-1)' }}>{value}</b><small>{hint}</small></div>
}

function EmptyChart({ icon, title, subtitle, actionLabel, onAction }: { icon: string; title: string; subtitle?: string; actionLabel?: string; onAction?: () => void }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-2 text-center">
      <span className="text-2xl opacity-30" style={{ color: 'var(--accent)' }}>
        {icon}
      </span>
      <span className="text-xs text-[var(--text-3)]">{title}</span>
      {subtitle && <span className="max-w-xs text-[10.5px] leading-relaxed text-[var(--text-4)]">{subtitle}</span>}
      {actionLabel && <button onClick={onAction} className="mt-2 rounded-lg border border-[var(--accent)] bg-[var(--accent-soft)] px-4 py-2 text-[10px] font-bold text-[var(--accent)]">{actionLabel}</button>}
    </div>
  )
}

function QualityPanel({ inst, raw, clean, dailyDays, dailyStatus, tickExpected, tickAudited, tickCoverage }: { inst: Instrument; raw: number; clean: number; dailyDays: number; dailyStatus?: string; tickExpected: number; tickAudited: number; tickCoverage: number }) {
  const rate = raw ? Math.round((clean / raw) * 100) : 0
  const metadata = { insCode: inst.ins_code, symbol: inst.name, underlying: inst.underlying || null, contractType: inst.contract_type, strike: inst.strike, expiryDate: inst.expiry_date, contractSize: inst.lot_size, rawDays: raw, cleanDays: clean, tickExpectedDays: tickExpected, tickAuditedDays: tickAudited, tickCoveragePct: tickCoverage }
  return (
    <div className="p-6">
      <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <QCard label="روزهای raw" value={faNum(raw)} color="var(--accent-2)" />
        <QCard label="روزهای clean" value={faNum(clean)} color="var(--accent)" />
        <QCard label="نرخ موفقیت" value={`${faNum(rate)}٪`} />
        <QCard label="کندل رسمی روزانه" value={faNum(dailyDays)} color={dailyStatus === 'corrupt' ? 'var(--neg)' : 'var(--pos)'} />
        <QCard label="ممیزی ریزمعامله" value={`${faNum(tickCoverage, 0)}٪`} color={tickCoverage >= 100 ? 'var(--pos)' : 'var(--accent-2)'} />
      </div>
      <div className="quality-layout">
        <section className="quality-ring-panel"><div className="quality-ring" style={{'--quality':`${rate}%`} as React.CSSProperties}><b>{faNum(rate)}٪</b><span>تبدیل پاک</span></div><div><b>تطبیق داده خام و پاک</b><p>{faNum(clean)} روز پاک از {faNum(raw)} روز خام آماده استفاده در نمودار است.</p></div></section>
        <section className="metadata-grid"><Meta label="کد ابزار" value={faDigits(inst.ins_code)}/><Meta label="نماد" value={faDigits(inst.name)}/><Meta label="دارایی پایه" value={faDigits(inst.underlying||'—')}/><Meta label="نوع قرارداد" value={inst.contract_type==='call'?'اختیار خرید':'اختیار فروش'}/><Meta label="قیمت اعمال" value={faNum(inst.strike)}/><Meta label="سررسید" value={faDate(inst.expiry_date)}/><Meta label="اندازه قرارداد" value={faNum(inst.lot_size)}/><Meta label="وضعیت روزانه" value={dailyStatus==='has_trades'?'دارای معامله':dailyStatus==='no_reported_trades'?'بدون معامله گزارش‌شده':dailyStatus==='corrupt'?'نیازمند بازسازی':'در انتظار ممیزی'}/></section>
      </div>
      <div className="mt-4"><div className="mb-2 flex justify-between text-[9px] text-[var(--text-3)]"><span>ممیزی ریزمعامله</span><b className="font-mono text-[var(--accent)]">{faNum(tickAudited)} از {faNum(tickExpected)} روز</b></div><div className="h-2 overflow-hidden rounded-full bg-[var(--surface-3)]"><i className="block h-full rounded-full bg-[var(--accent)]" style={{width:`${Math.min(100,tickCoverage)}%`}}/></div></div>
      <details className="raw-metadata mt-4"><summary>مشاهده متادیتای خام</summary><pre dir="ltr">{JSON.stringify(metadata,null,2)}</pre></details>
    </div>
  )
}

function Meta({label,value}:{label:string;value:string}) { return <div><span>{label}</span><b>{value}</b></div> }

function QCard({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div className="glass rounded-2xl p-4">
      <div className="mb-1.5 text-[11px] text-[var(--text-3)]">{label}</div>
      <div className="font-mono text-xl font-bold" style={{ color: color ?? 'var(--text-1)' }}>
        {value}
      </div>
    </div>
  )
}
