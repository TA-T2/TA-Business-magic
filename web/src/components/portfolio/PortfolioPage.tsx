import { useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { useAddPosition, useDeletePosition, usePortfolio, useUpdatePositionWeight } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { AnimatedNumber } from '../ui/AnimatedNumber'
import { Skeleton } from '../ui/Skeleton'
import { faDate, faNum, faPercent } from '../../lib/format'
import type { Instrument } from '../../types'
import { PnlBarChart } from './PnlBarChart'
import { AllocationDonut } from './AllocationDonut'
import { PortfolioPerformanceChart } from './PortfolioPerformanceChart'

const PERIODS = [{ value: 2, label: '۲ روز' }, { value: 7, label: '۷ روز' }, { value: 30, label: '۳۰ روز' }, { value: 90, label: '۳ ماه' }, { value: 365, label: 'یک سال' }, { value: 0, label: 'از ابتدا' }]

export function PortfolioPage({ instruments, onSelect }: { instruments: Instrument[]; onSelect: (i: Instrument) => void }) {
  const { user } = useAuth()
  const [period, setPeriod] = useState(30)
  const { data, isLoading, isFetching, isError, dataUpdatedAt, refetch } = usePortfolio(period)
  const addPosition = useAddPosition()
  const deletePosition = useDeletePosition()
  const updateWeight = useUpdatePositionWeight()

  const [search, setSearch] = useState('')
  const [picked, setPicked] = useState<Instrument | null>(null)
  const [side, setSide] = useState<'long' | 'short'>('long')
  const [quantity, setQuantity] = useState('1')
  const [entryPrice, setEntryPrice] = useState('')
  const [formError, setFormError] = useState('')
  const [weightDrafts, setWeightDrafts] = useState<Record<number, number>>({})

  const searchHits = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (!q || picked) return []
    return instruments.filter((i) => i.name.toLowerCase().includes(q) || i.ins_code.includes(q)).slice(0, 8)
  }, [instruments, search, picked])

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setFormError('')
    if (!picked) {
      setFormError('ابتدا یک قرارداد انتخاب کنید')
      return
    }
    const qty = parseFloat(quantity)
    const price = parseFloat(entryPrice)
    if (!qty || qty <= 0 || Number.isNaN(price) || price < 0) {
      setFormError('تعداد و قیمت ورود باید معتبر باشند')
      return
    }
    try {
      await addPosition.mutateAsync({ ins_code: picked.ins_code, side, quantity: qty, entry_price: price })
      setPicked(null)
      setSearch('')
      setQuantity('1')
      setEntryPrice('')
    } catch {
      setFormError('خطا در ثبت موقعیت')
    }
  }

  const serverPositions = useMemo(() => data?.positions ?? [], [data?.positions])
  const positions = useMemo(() => serverPositions.map((position) => ({
    ...position,
    target_weight: weightDrafts[position.id] ?? position.target_weight,
  })), [serverPositions, weightDrafts])
  const summary = data?.summary
  const performance = data?.performance
  const riskSnapshot = useMemo(() => {
    const exposures = new Map<string, number>()
    let grossExposure = 0
    for (const position of positions) {
      const exposure = Math.abs(position.market_value ?? position.cost_basis)
      grossExposure += exposure
      exposures.set(position.underlying || 'نامشخص', (exposures.get(position.underlying || 'نامشخص') ?? 0) + exposure)
    }
    const largest = [...exposures.entries()].sort((a, b) => b[1] - a[1])[0]
    return {
      winners: positions.filter((p) => (p.pnl ?? 0) > 0).length,
      losers: positions.filter((p) => (p.pnl ?? 0) < 0).length,
      liveCount: summary?.live_positions ?? positions.filter((p) => p.price_source === 'live').length,
      historicalCount: summary?.historical_positions ?? positions.filter((p) => p.price_source === 'historical').length,
      valuedCount: summary?.valued_positions ?? positions.filter((p) => p.current_price != null).length,
      concentration: grossExposure && largest ? Math.round((largest[1] / grossExposure) * 100) : 0,
      concentratedAsset: largest?.[0] ?? '—',
      grossExposure,
      totalReturn: summary?.return_pct ?? 0,
      targetTotal: positions.reduce((sum, position) => sum + (position.target_weight || 0), 0),
    }
  }, [positions, summary])

  const rebalanceRows = useMemo(() => positions.map((position) => {
    const currentValue = Math.abs(position.market_value ?? position.cost_basis)
    const targetValue = riskSnapshot.grossExposure * (position.target_weight || 0) / 100
    return { position, currentValue, targetValue, gap: targetValue - currentValue }
  }), [positions, riskSnapshot.grossExposure])

  function changeWeight(id: number, value: number) {
    setWeightDrafts((current) => ({ ...current, [id]: value }))
  }

  function commitWeight(id: number, value: number) {
    updateWeight.mutate({ id, targetWeight: value }, {
      onSuccess: () => setWeightDrafts((current) => {
        const next = { ...current }
        delete next[id]
        return next
      }),
    })
  }

  if (!user) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
        <span className="text-3xl opacity-30" style={{ color: 'var(--accent)' }}>◆</span>
        <h2 className="heading-display text-base">پورتفولیوی شما هنوز قفل است</h2>
        <p className="max-w-sm text-[11px] leading-6 text-[var(--text-3)]">وارد حساب شوید تا قیمت روز موقعیت‌ها، سود و زیان، وزن هر دارایی و تمرکز ریسک را یک‌جا ببینید.</p>
      </div>
    )
  }

  return (
    <div className="mx-auto flex h-full w-full max-w-[1600px] flex-col gap-4 overflow-y-auto px-3 py-4 sm:gap-5 sm:p-6 [&>*]:shrink-0">
      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
        <span className="kicker mb-1.5 block">دفتر موقعیت‌ها</span>
        <div className="flex flex-wrap items-end justify-between gap-2"><div><h2 className="heading-brand text-2xl">پورتفولیوی من</h2><p className="mt-2 text-[11px] text-[var(--text-3)]">قیمت روز، سود و زیان و برنامهٔ تعدیل موقعیت‌ها را همین‌جا دنبال کنید.</p></div><button type="button" onClick={() => refetch()} disabled={isFetching} className="live-pill disabled:opacity-60"><i className="live-pulse" />{isFetching ? 'در حال تازه‌سازی…' : `تازه‌سازی خودکار · ${dataUpdatedAt ? new Date(dataUpdatedAt).toLocaleTimeString('fa-IR', { hour: '2-digit', minute: '2-digit' }) : 'اکنون'}`}</button></div>
      </motion.div>

      {isError && <div className="rounded-2xl border border-[var(--neg)]/30 bg-[var(--neg-soft)] px-4 py-3 text-[11px] text-[var(--text-2)]"><b className="block text-[var(--neg)]">اطلاعات پورتفولیو دریافت نشد</b><span className="mt-1 block">اتصال سرویس برقرار نیست یا نسخهٔ در حال اجرا قدیمی است. دوباره تلاش کنید.</span><button type="button" onClick={() => refetch()} className="mt-2 rounded-lg border border-[var(--neg)]/30 px-3 py-1.5 text-[10px] text-[var(--neg)]">تلاش دوباره</button></div>}

      <div className="glass flex flex-wrap items-center justify-between gap-3 rounded-2xl p-3">
        <div><span className="kicker block">بازهٔ ارزیابی</span><p className="mt-1 text-[10px] text-[var(--text-4)]">عملکرد بر اساس بازهٔ انتخابی محاسبه می‌شود.</p></div>
        <div className="flex max-w-full gap-1 overflow-x-auto rounded-xl bg-[var(--surface-2)] p-1" role="group" aria-label="بازه عملکرد پورتفولیو">
          {PERIODS.map((item) => <button key={item.value} type="button" onClick={() => setPeriod(item.value)} className="shrink-0 rounded-lg px-3 py-2 text-[10px] transition-all" style={{background: period === item.value ? 'var(--accent-soft)' : 'transparent', color: period === item.value ? 'var(--accent)' : 'var(--text-3)', border: period === item.value ? '1px solid var(--accent)' : '1px solid transparent'}}>{item.label}</button>)}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <SummaryCard label="تعداد موقعیت‌ها" value={summary?.total_positions ?? null} />
        <SummaryCard
          label="تغییر سود/زیان در بازه"
          value={performance?.pnl_change ?? summary?.total_pnl ?? null}
          color={(performance?.pnl_change ?? summary?.total_pnl ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)'}
        />
        <SummaryCard label="ارزش روز" value={summary?.total_market_value ?? null} />
        <SummaryCard label="بازده بازه" value={positions.length ? performance?.return_change_pct ?? summary?.return_pct ?? 0 : null} suffix="٪" digits={1} color={(performance?.return_change_pct ?? summary?.return_pct ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)'} />
      </div>

      {positions.length > 0 && <div className="glass glass-top-accent h-72 rounded-2xl p-4 sm:h-80 sm:p-5"><div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div><span className="kicker block">مسیر عملکرد</span><h3 className="mt-1 text-sm font-bold">روند ارزش‌گذاری در {PERIODS.find((item) => item.value === period)?.label}</h3></div><span className="text-[9px] text-[var(--text-4)]">قیمت‌های پایانی ذخیره‌شده و آخرین قیمت بازار</span></div><div className="h-[calc(100%-44px)]"><PortfolioPerformanceChart points={performance?.points ?? []} /></div></div>}

      {positions.length > 0 && (
        <div className="glass relative min-h-[152px] overflow-hidden rounded-2xl p-4 sm:p-5">
          <div className="pointer-events-none absolute inset-y-0 right-0 w-1 bg-[var(--brand-gradient)]" />
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="kicker block">وضعیت همین لحظه</span>
              <h3 className="mt-1 text-sm font-bold text-[var(--text-1)]">نبض ریسک پورتفولیو</h3>
            </div>
            <span className="rounded-full border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1 font-mono text-[10px] text-[var(--text-3)]">
              قیمت زنده {faNum(riskSnapshot.liveCount)} از {faNum(positions.length)} موقعیت
            </span>
          </div>
          <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
            <RiskMetric label="موقعیت‌های مثبت" value={riskSnapshot.winners} tone="var(--pos)" />
            <RiskMetric label="موقعیت‌های منفی" value={riskSnapshot.losers} tone="var(--neg)" />
            <RiskMetric label="تمرکز بیشینه" value={`${faNum(riskSnapshot.concentration)}٪`} detail={riskSnapshot.concentratedAsset} />
            <RiskMetric
              label="قیمت‌گذاری‌شده"
              value={`${faNum(riskSnapshot.valuedCount)} از ${faNum(positions.length)}`}
              detail={riskSnapshot.historicalCount ? `${faNum(riskSnapshot.historicalCount)} مورد با آخرین قیمت تاریخی` : 'همه با قیمت زنده'}
              tone={riskSnapshot.valuedCount === positions.length ? 'var(--pos)' : 'var(--warn)'}
            />
          </div>
          {riskSnapshot.targetTotal !== 100 && <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--accent-2)]/30 bg-[var(--accent-2-soft)] px-3 py-2 text-[10px]"><span className="text-[var(--text-2)]">برنامه تخصیص کامل نیست؛ مجموع وزن‌های هدف باید به ۱۰۰٪ برسد.</span><b className="font-mono text-[var(--accent-2)]">مجموع فعلی {faNum(riskSnapshot.targetTotal, 0)}٪</b></div>}
        </div>
      )}

      {positions.length > 0 && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          <div className="glass glass-top-accent h-72 rounded-2xl p-3 sm:h-80 sm:p-4">
            <span className="kicker mb-2 block px-1">سود و زیان هر موقعیت</span>
            <div className="h-[calc(100%-24px)]">
              <PnlBarChart positions={positions} />
            </div>
          </div>
          <div className="glass glass-top-accent h-72 rounded-2xl p-3 sm:h-80 sm:p-4">
            <span className="kicker mb-2 block px-1">ترکیب فعلی در برابر وزن هدف</span>
            <div className="h-[calc(100%-24px)]">
              <AllocationDonut positions={positions} />
            </div>
          </div>
        </div>
      )}

      {positions.length > 0 && (
        <div className="glass glass-top-accent rounded-2xl p-4 sm:p-5">
          <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
            <div><span className="kicker block">برنامهٔ تعدیل</span><h3 className="mt-1 text-sm font-bold text-[var(--text-1)]">اثر وزن‌های هدف روی پورتفولیو</h3><p className="mt-1 text-[10px] leading-5 text-[var(--text-4)]">اسلایدر هر موقعیت را جابه‌جا کنید؛ مبلغ پیشنهادی افزایش یا کاهش همان لحظه محاسبه می‌شود.</p></div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-left"><span className="block text-[9px] text-[var(--text-4)]">جمع وزن هدف</span><b className="font-mono text-sm" style={{ color: Math.round(riskSnapshot.targetTotal) === 100 ? 'var(--pos)' : 'var(--warn)' }}>{faNum(riskSnapshot.targetTotal, 0)}٪</b></div>
          </div>
          <div className="grid gap-2 lg:grid-cols-2">
            {rebalanceRows.map(({ position, currentValue, targetValue, gap }) => (
              <div key={position.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/65 p-3">
                <div className="mb-2 flex items-start justify-between gap-3"><div className="min-w-0"><b className="block truncate text-[11px] text-[var(--text-1)]">{position.name}</b><span className="text-[9px] text-[var(--text-4)]">فعلی {faNum(currentValue)} ریال · هدف {faNum(targetValue)} ریال</span></div><b className="shrink-0 font-mono text-[10px]" style={{ color: Math.abs(gap) < riskSnapshot.grossExposure * 0.005 ? 'var(--text-3)' : gap > 0 ? 'var(--pos)' : 'var(--neg)' }}>{Math.abs(gap) < riskSnapshot.grossExposure * 0.005 ? 'متعادل' : `${gap > 0 ? 'افزایش' : 'کاهش'} ${faNum(Math.abs(gap))}`}</b></div>
                <WeightControl value={position.target_weight ?? 0} actual={riskSnapshot.grossExposure ? currentValue / riskSnapshot.grossExposure * 100 : 0} onChange={(value) => changeWeight(position.id, value)} onCommit={(value) => commitWeight(position.id, value)} />
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="glass glass-top-accent rounded-2xl p-4">
        <div className="mb-4"><span className="kicker block">ثبت معامله</span><h3 className="mt-1 text-sm font-bold">موقعیت جدید را به دفتر معاملات اضافه کنید</h3><p className="mt-1 text-[10px] text-[var(--text-4)]">قیمت ورود مبنای محاسبه سود و زیان است؛ قیمت جاری به‌صورت خودکار از بازار خوانده می‌شود.</p></div>
        <form onSubmit={submit} className="grid grid-cols-1 items-end gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(260px,1fr)_auto_96px_128px_auto]">
          <div className="relative min-w-0 sm:col-span-2 lg:col-span-1">
            <label className="mb-1 block text-[11px] text-[var(--text-3)]">نماد</label>
            <input
              value={picked ? picked.name : search}
              onChange={(e) => {
                setPicked(null)
                setSearch(e.target.value)
              }}
              placeholder="جستجوی نماد..."
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs text-[var(--text-1)] outline-none focus:border-[var(--accent)]"
            />
            {searchHits.length > 0 && (
              <div className="glass absolute z-20 mt-1 max-h-48 w-full overflow-y-auto rounded-lg">
                {searchHits.map((i) => (
                  <div
                    key={i.ins_code}
                    onClick={() => {
                      setPicked(i)
                      setSearch('')
                    }}
                    className="cursor-pointer px-3 py-2 text-xs transition-colors hover:bg-[var(--surface-2)]"
                  >
                    {i.name} <span className="font-mono text-[var(--text-4)]">· {faNum(i.strike)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div>
            <label className="mb-1 block text-[11px] text-[var(--text-3)]">جهت</label>
            <div className="flex gap-1">
              {(['long', 'short'] as const).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSide(s)}
                  className="rounded-lg px-3 py-2 text-[11px] transition-all"
                  style={{
                    background: side === s ? 'var(--accent-soft)' : 'var(--surface-2)',
                    color: side === s ? 'var(--accent)' : 'var(--text-3)',
                    border: `1px solid ${side === s ? 'var(--accent)' : 'var(--border)'}`,
                  }}
                >
                  {s === 'long' ? 'خرید' : 'فروش'}
                </button>
              ))}
            </div>
          </div>

          <div className="w-full lg:w-24">
            <label className="mb-1 block text-[11px] text-[var(--text-3)]">تعداد</label>
            <input
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              type="number"
              min="1"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 font-mono text-xs text-[var(--text-1)] outline-none focus:border-[var(--accent)]"
            />
          </div>

          <div className="w-full lg:w-32">
            <label className="mb-1 block text-[11px] text-[var(--text-3)]">قیمت ورود</label>
            <input
              value={entryPrice}
              onChange={(e) => setEntryPrice(e.target.value)}
              type="number"
              placeholder="ریال"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 font-mono text-xs text-[var(--text-1)] outline-none focus:border-[var(--accent)]"
            />
          </div>

          <button
            type="submit"
            disabled={addPosition.isPending}
            className="rounded-lg px-5 py-2.5 text-xs font-bold text-[var(--bg)] disabled:opacity-50 sm:col-span-2 lg:col-span-1 lg:py-2"
            style={{ background: 'var(--brand-gradient)' }}
          >
            افزودن
          </button>
        </form>
        {formError && <p className="mt-2 text-[11px]" style={{ color: 'var(--neg)' }}>{formError}</p>}
      </div>

      <div className="grid gap-3 md:hidden">
        {positions.map((p) => (
          <article key={p.id} className="glass overflow-hidden rounded-2xl p-4">
            <div className="flex items-start justify-between gap-3">
              <button className="text-right" onClick={() => { const inst = instruments.find((i) => i.ins_code === p.ins_code); if (inst) onSelect(inst) }}><b className="block text-sm text-[var(--text-1)]">{p.name}</b><span className="mt-1 block text-[9px] text-[var(--text-4)]">سررسید {faDate(p.expiry_date)}</span></button>
              <div className="text-left"><b className="font-mono text-sm" style={{ color: (p.pnl ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)' }}>{p.pnl_pct != null ? `${p.pnl_pct > 0 ? '+' : ''}${faNum(p.pnl_pct, 1)}٪` : '—'}</b><span className="block text-[9px] text-[var(--text-4)]">سود و زیان {p.pnl != null ? faNum(p.pnl) : '—'}</span></div>
            </div>
            <div className="my-3 grid grid-cols-3 gap-2 rounded-xl bg-[var(--surface-2)] p-3 text-center"><Mini label="جهت" value={p.side === 'long' ? 'خرید' : 'فروش'} /><Mini label="ورود" value={faNum(p.entry_price)} /><Mini label={p.price_source === 'historical' ? 'آخرین ثبت' : 'اکنون'} value={p.current_price != null ? faNum(p.current_price) : '—'} /></div>
            <WeightControl value={p.target_weight ?? 0} actual={riskSnapshot.grossExposure ? Math.abs(p.market_value ?? p.cost_basis) / riskSnapshot.grossExposure * 100 : 0} onChange={(value) => changeWeight(p.id, value)} onCommit={(value) => commitWeight(p.id, value)} />
            <button onClick={() => deletePosition.mutate(p.id)} className="mt-3 w-full rounded-lg border border-[var(--border)] py-2 text-[10px] text-[var(--text-3)]">حذف موقعیت</button>
          </article>
        ))}
      </div>

      <div className="glass glass-top-accent hidden overflow-hidden rounded-2xl md:block">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] font-mono text-xs">
            <thead className="text-[10px] text-[var(--text-3)]" style={{ background: 'var(--surface-2)' }}>
              <tr>
                <th className="px-3 py-2.5 text-right">نماد</th>
                <th className="px-3 py-2.5">جهت</th>
                <th className="px-3 py-2.5">تعداد</th>
                <th className="px-3 py-2.5">قیمت ورود</th>
                <th className="px-3 py-2.5">قیمت فعلی</th>
                <th className="px-3 py-2.5">سود/زیان</th>
                <th className="px-3 py-2.5">درصد</th>
                <th className="min-w-40 px-3 py-2.5">وزن هدف</th>
                <th className="px-3 py-2.5">سررسید</th>
                <th className="px-3 py-2.5"></th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr>
                  <td colSpan={10} className="p-4">
                    <Skeleton className="h-20 w-full" />
                  </td>
                </tr>
              ) : positions.length === 0 ? (
                <tr>
                  <td colSpan={10} className="py-10 text-center text-[var(--text-4)]">
                    هنوز معامله‌ای ثبت نکرده‌اید؛ از فرم بالا اولین موقعیت را اضافه کنید.
                  </td>
                </tr>
              ) : (
                positions.map((p) => (
                  <tr key={p.id} className="text-center transition-colors hover:bg-[var(--surface-2)]">
                    <td
                      className="cursor-pointer px-3 py-2 text-right font-medium text-[var(--text-1)]"
                      onClick={() => {
                        const inst = instruments.find((i) => i.ins_code === p.ins_code)
                        if (inst) onSelect(inst)
                      }}
                    >
                      {p.name}
                    </td>
                    <td className="px-3 py-2" style={{ color: p.side === 'long' ? 'var(--pos)' : 'var(--neg)' }}>
                      {p.side === 'long' ? 'خرید' : 'فروش'}
                    </td>
                    <td className="px-3 py-2 text-[var(--text-2)]">{faNum(p.quantity)}</td>
                    <td className="px-3 py-2 text-[var(--text-2)]">{faNum(p.entry_price)}</td>
                    <td className="px-3 py-2 text-[var(--text-2)]"><span className="block">{p.current_price != null ? faNum(p.current_price) : '—'}</span>{p.price_source === 'historical' && <span className="block text-[8px] text-[var(--warn)]">آخرین قیمت تاریخی</span>}{p.price_source === 'live' && <span className="block text-[8px] text-[var(--pos)]">زنده</span>}</td>
                    <td className="px-3 py-2 font-semibold" style={{ color: (p.pnl ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)' }}>
                      {p.pnl != null ? faNum(p.pnl) : '—'}
                    </td>
                    <td className="px-3 py-2" style={{ color: (p.pnl_pct ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)' }}>
                      {faPercent(p.pnl_pct, 1, true)}
                    </td>
                    <td className="px-3 py-2">
                      <WeightControl value={p.target_weight ?? 0} actual={riskSnapshot.grossExposure ? Math.abs(p.market_value ?? p.cost_basis) / riskSnapshot.grossExposure * 100 : 0} onChange={(value) => changeWeight(p.id, value)} onCommit={(value) => commitWeight(p.id, value)} />
                    </td>
                    <td className="px-3 py-2 text-[var(--text-3)]">{faDate(p.expiry_date)}</td>
                    <td className="px-3 py-2">
                      <button
                        onClick={() => deletePosition.mutate(p.id)}
                        className="text-[var(--text-4)] transition-colors hover:text-[var(--neg)]"
                        aria-label="حذف"
                      >
                        ✕
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

function Mini({ label, value }: { label: string; value: string }) {
  return <div><span className="block text-[9px] text-[var(--text-4)]">{label}</span><b className="mt-1 block font-mono text-[11px] text-[var(--text-2)]">{value}</b></div>
}

function RiskMetric({ label, value, detail, tone }: { label: string; value: string | number; detail?: string; tone?: string }) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 px-3 py-3">
      <span className="block text-[10px] text-[var(--text-4)]">{label}</span>
      <strong className="numeric-value mt-1 block font-mono text-sm" style={{ color: tone ?? 'var(--text-1)' }}>{typeof value === 'number' ? faNum(value) : value}</strong>
      {detail && <span className="mt-1 block truncate text-[9px] text-[var(--text-3)]">{detail}</span>}
    </div>
  )
}

function SummaryCard({ label, value, color, suffix = '', digits = 0 }: { label: string; value: number | null; color?: string; suffix?: string; digits?: number }) {
  return (
    <div className="glass min-w-0 overflow-hidden rounded-2xl p-4">
      <div className="mb-1.5 text-[11px] text-[var(--text-3)]">{label}</div>
      <div className="truncate font-mono text-[clamp(1rem,1.8vw,1.35rem)] font-bold" style={{ color: color ?? 'var(--text-1)' }} title={value == null ? undefined : String(value)}>
        {value == null ? '—' : <><AnimatedNumber value={value} digits={digits} />{suffix}</>}
      </div>
    </div>
  )
}

function WeightControl({ value, actual, onChange, onCommit }: { value: number; actual: number; onChange: (value: number) => void; onCommit: (value: number) => void }) {
  return <div className="min-w-36">
    <div className="mb-1 flex justify-between text-[9px]"><span className="text-[var(--text-4)]">فعلی {faNum(actual, 0)}٪</span><b className="text-[var(--accent)]">هدف {faNum(value, 0)}٪</b></div>
    <input aria-label="وزن هدف" type="range" min="0" max="100" step="1" value={value} onChange={(event) => onChange(Number(event.target.value))} onPointerUp={() => onCommit(value)} onKeyUp={() => onCommit(value)} className="portfolio-range w-full" />
  </div>
}
