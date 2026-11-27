import { useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { useAddPosition, useDeletePosition, usePortfolio } from '../../hooks/useApi'
import { useAuth } from '../../context/AuthContext'
import { AnimatedNumber } from '../ui/AnimatedNumber'
import { Skeleton } from '../ui/Skeleton'
import { faDate, faNum } from '../../lib/format'
import type { Instrument } from '../../types'
import { PnlBarChart } from './PnlBarChart'
import { AllocationDonut } from './AllocationDonut'

export function PortfolioPage({ instruments, onSelect }: { instruments: Instrument[]; onSelect: (i: Instrument) => void }) {
  const { user } = useAuth()
  const { data, isLoading } = usePortfolio()
  const addPosition = useAddPosition()
  const deletePosition = useDeletePosition()

  const [search, setSearch] = useState('')
  const [picked, setPicked] = useState<Instrument | null>(null)
  const [side, setSide] = useState<'long' | 'short'>('long')
  const [quantity, setQuantity] = useState('1')
  const [entryPrice, setEntryPrice] = useState('')
  const [formError, setFormError] = useState('')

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

  const positions = data?.positions ?? []
  const summary = data?.summary
  const riskSnapshot = useMemo(() => {
    const valued = positions.filter((p) => p.current_price != null)
    const exposures = new Map<string, number>()
    let grossExposure = 0
    for (const position of positions) {
      const exposure = Math.abs(position.quantity * (position.current_price ?? position.entry_price))
      grossExposure += exposure
      exposures.set(position.underlying || 'نامشخص', (exposures.get(position.underlying || 'نامشخص') ?? 0) + exposure)
    }
    const largest = [...exposures.entries()].sort((a, b) => b[1] - a[1])[0]
    return {
      winners: positions.filter((p) => (p.pnl ?? 0) > 0).length,
      losers: positions.filter((p) => (p.pnl ?? 0) < 0).length,
      liveCoverage: positions.length ? Math.round((valued.length / positions.length) * 100) : 0,
      concentration: grossExposure && largest ? Math.round((largest[1] / grossExposure) * 100) : 0,
      concentratedAsset: largest?.[0] ?? '—',
    }
  }, [positions])

  if (!user) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
        <span className="text-3xl opacity-30" style={{ color: 'var(--accent)' }}>◆</span>
        <h2 className="heading-display text-base">برای مشاهده پورتفولیو وارد شوید</h2>
        <p className="max-w-xs text-[11px] text-[var(--text-3)]">از دکمه ورود در نوار بالا استفاده کنید</p>
      </div>
    )
  }

  return (
    <div className="flex h-full flex-col gap-5 overflow-y-auto p-6">
      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
        <span className="kicker mb-1.5 block">Portfolio</span>
        <h2 className="heading-brand text-2xl">پورتفولیوی من</h2>
      </motion.div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <SummaryCard label="تعداد موقعیت‌ها" value={summary?.total_positions ?? null} />
        <SummaryCard
          label="سود/زیان کل"
          value={summary?.total_pnl ?? null}
          color={summary && summary.total_pnl >= 0 ? 'var(--pos)' : 'var(--neg)'}
        />
        <SummaryCard label="بهای تمام‌شده" value={summary?.total_cost_basis ?? null} />
      </div>

      {positions.length > 0 && (
        <div className="glass relative overflow-hidden rounded-2xl p-4">
          <div className="pointer-events-none absolute inset-y-0 right-0 w-1 bg-[var(--brand-gradient)]" />
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="kicker block">Portfolio pulse</span>
              <h3 className="mt-1 text-sm font-bold text-[var(--text-1)]">نبض ریسک پورتفولیو</h3>
            </div>
            <span className="rounded-full border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1 font-mono text-[10px] text-[var(--text-3)]">
              پوشش قیمت زنده {faNum(riskSnapshot.liveCoverage)}٪
            </span>
          </div>
          <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
            <RiskMetric label="موقعیت‌های مثبت" value={riskSnapshot.winners} tone="var(--pos)" />
            <RiskMetric label="موقعیت‌های منفی" value={riskSnapshot.losers} tone="var(--neg)" />
            <RiskMetric label="تمرکز بیشینه" value={`${faNum(riskSnapshot.concentration)}٪`} detail={riskSnapshot.concentratedAsset} />
            <RiskMetric
              label="کیفیت پوشش"
              value={riskSnapshot.liveCoverage >= 80 ? 'مناسب' : 'نیازمند داده'}
              tone={riskSnapshot.liveCoverage >= 80 ? 'var(--pos)' : 'var(--warn)'}
            />
          </div>
        </div>
      )}

      {positions.length > 0 && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="glass glass-top-accent h-64 rounded-2xl p-3">
            <span className="kicker mb-2 block px-1">سود و زیان هر موقعیت</span>
            <div className="h-[calc(100%-24px)]">
              <PnlBarChart positions={positions} />
            </div>
          </div>
          <div className="glass glass-top-accent h-64 rounded-2xl p-3">
            <span className="kicker mb-2 block px-1">تخصیص بر اساس دارایی پایه</span>
            <div className="h-[calc(100%-24px)]">
              <AllocationDonut positions={positions} />
            </div>
          </div>
        </div>
      )}

      <div className="glass glass-top-accent rounded-2xl p-4">
        <span className="kicker mb-3 block">افزودن موقعیت جدید</span>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <div className="relative min-w-[220px] flex-1">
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

          <div className="w-24">
            <label className="mb-1 block text-[11px] text-[var(--text-3)]">تعداد</label>
            <input
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              type="number"
              min="1"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 font-mono text-xs text-[var(--text-1)] outline-none focus:border-[var(--accent)]"
            />
          </div>

          <div className="w-32">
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
            className="rounded-lg px-5 py-2 text-xs font-bold text-[var(--bg)] disabled:opacity-50"
            style={{ background: 'var(--brand-gradient)' }}
          >
            افزودن
          </button>
        </form>
        {formError && <p className="mt-2 text-[11px]" style={{ color: 'var(--neg)' }}>{formError}</p>}
      </div>

      <div className="glass glass-top-accent overflow-hidden rounded-2xl">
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
                <th className="px-3 py-2.5">سررسید</th>
                <th className="px-3 py-2.5"></th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr>
                  <td colSpan={9} className="p-4">
                    <Skeleton className="h-20 w-full" />
                  </td>
                </tr>
              ) : positions.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-[var(--text-4)]">
                    هنوز موقعیتی اضافه نکرده‌اید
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
                    <td className="px-3 py-2 text-[var(--text-2)]">{p.current_price != null ? faNum(p.current_price) : '—'}</td>
                    <td className="px-3 py-2 font-semibold" style={{ color: (p.pnl ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)' }}>
                      {p.pnl != null ? faNum(p.pnl) : '—'}
                    </td>
                    <td className="px-3 py-2" style={{ color: (p.pnl_pct ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)' }}>
                      {p.pnl_pct != null ? `${p.pnl_pct > 0 ? '+' : ''}${p.pnl_pct.toFixed(1)}٪` : '—'}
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

function RiskMetric({ label, value, detail, tone }: { label: string; value: string | number; detail?: string; tone?: string }) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 px-3 py-3">
      <span className="block text-[10px] text-[var(--text-4)]">{label}</span>
      <strong className="mt-1 block font-mono text-sm" style={{ color: tone ?? 'var(--text-1)' }}>{value}</strong>
      {detail && <span className="mt-1 block truncate text-[9px] text-[var(--text-3)]">{detail}</span>}
    </div>
  )
}

function SummaryCard({ label, value, color }: { label: string; value: number | null; color?: string }) {
  return (
    <div className="glass rounded-2xl p-4">
      <div className="mb-1.5 text-[11px] text-[var(--text-3)]">{label}</div>
      <div className="font-mono text-xl font-bold" style={{ color: color ?? 'var(--text-1)' }}>
        {value == null ? '—' : <AnimatedNumber value={value} />}
      </div>
    </div>
  )
}
