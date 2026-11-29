import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import type { Instrument, LiveQuote } from '../../types'
import { faDate, faDigits, faNum } from '../../lib/format'
import { useLiveChain } from '../../hooks/useApi'

interface Props {
  instruments: Instrument[]
  underlying: string
  onSelect: (i: Instrument) => void
}

export function OptionChain({ instruments, underlying, onSelect }: Props) {
  const underlyingInsts = useMemo(() => instruments.filter((i) => i.underlying === underlying), [instruments, underlying])
  const { data: liveQuotes } = useLiveChain(underlying)

  const liveByInsCode = useMemo(() => {
    const m = new Map<string, LiveQuote>()
    for (const q of liveQuotes ?? []) m.set(q.ins_code, q)
    return m
  }, [liveQuotes])

  const livePrice = liveQuotes?.[0]?.underlying_price
  const hasLive = (liveQuotes?.length ?? 0) > 0

  const expiries = useMemo(
    () => [...new Set(underlyingInsts.map((i) => i.expiry_date).filter(Boolean))].sort((a, b) => a - b),
    [underlyingInsts],
  )

  const preferredExpiry = useMemo(() => {
    const liveExpiries = new Set((liveQuotes ?? []).map((q) => q.expiry_date))
    const today = Number(new Date().toISOString().slice(0, 10).replaceAll('-', ''))
    return expiries.find((e) => liveExpiries.has(e) && e >= today) ?? expiries.find((e) => e >= today) ?? expiries.at(-1)
  }, [expiries, liveQuotes])
  const [expiry, setExpiry] = useState<number | undefined>()
  const activeExpiry = expiry && expiries.includes(expiry) ? expiry : preferredExpiry

  const [spot, setSpot] = useState('')
  useEffect(() => {
    if (livePrice && !spot) setSpot(String(livePrice))
  }, [livePrice]) // eslint-disable-line react-hooks/exhaustive-deps
  const spotNum = parseFloat(spot) || 0

  const rows = useMemo(() => {
    const atExpiry = underlyingInsts.filter((i) => i.expiry_date === activeExpiry)
    const strikes = [...new Set(atExpiry.map((i) => i.strike).filter(Boolean))].sort((a, b) => a - b)
    const callMap = new Map(atExpiry.filter((i) => i.contract_type === 'call').map((i) => [i.strike, i]))
    const putMap = new Map(atExpiry.filter((i) => i.contract_type === 'put').map((i) => [i.strike, i]))
    return strikes.map((s) => ({ strike: s, call: callMap.get(s), put: putMap.get(s) }))
  }, [underlyingInsts, activeExpiry])

  return (
    <div className="flex h-full flex-col">
      <div className="chain-toolbar flex flex-wrap items-center gap-3 border-b border-[var(--border)] bg-[var(--surface-1)] px-3 py-3 sm:px-4">
        <div className="ml-3">
          <div className="kicker">ماتریس اختیار {underlying}</div>
          <div className="mt-1 text-[9px] text-[var(--text-4)]">ردیف‌های رنگی داخل پول هستند</div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[11px] text-[var(--text-3)]">قیمت لحظه‌ای دارایی پایه</span>
          <input
            value={spot}
            onChange={(e) => setSpot(e.target.value)}
            placeholder="مثلاً ۱۵۰۰۰"
            className="w-28 rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1 font-mono text-xs text-[var(--text-1)] outline-none focus:border-[var(--border-strong)]"
          />
          {livePrice ? (
            <span className="rounded px-1.5 py-0.5 text-[10px]" style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}>
              زنده
            </span>
          ) : (
            <span className="text-[10px] text-[var(--text-4)]">بدون داده زنده</span>
          )}
        </div>
        <select
          value={activeExpiry ?? ''}
          onChange={(e) => setExpiry(Number(e.target.value))}
          className="mr-auto rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1 text-xs text-[var(--text-1)] outline-none"
        >
          {expiries.map((e) => (
            <option key={e} value={e}>
              {faDate(e)}
            </option>
          ))}
        </select>
      </div>

      <div className="chain-scroll flex-1 overflow-auto">
        <table className="w-full min-w-[880px] table-fixed border-collapse font-mono text-[11px]">
          <thead className="sticky top-0 z-10 bg-[var(--surface-2)]">
            <tr>
              <th colSpan={hasLive ? 4 : 2} className="overflow-hidden border-b border-[var(--border)] px-5 py-2 text-center text-[10px] font-semibold" style={{ color: 'var(--call)' }}>
                <span className="inline-flex max-w-full items-center gap-2 whitespace-nowrap"><bdi>Call</bdi><span>اختیار خرید</span></span>
              </th>
              <th className="border-b border-[var(--border)] py-2 text-center text-[10px] font-semibold text-[var(--text-2)]">Strike</th>
              <th colSpan={hasLive ? 4 : 2} className="overflow-hidden border-b border-[var(--border)] px-5 py-2 text-center text-[10px] font-semibold" style={{ color: 'var(--put)' }}>
                <span className="inline-flex max-w-full items-center gap-2 whitespace-nowrap"><bdi>Put</bdi><span>اختیار فروش</span></span>
              </th>
            </tr>
            {hasLive && (
              <tr className="text-center text-[9px] text-[var(--text-3)]">
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">نماد</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">آخرین</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">تقاضا</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">عرضه</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">اعمال</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">عرضه</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">تقاضا</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">آخرین</th>
                <th className="border-b border-[var(--border)] px-2 py-1.5 text-center">نماد</th>
              </tr>
            )}
          </thead>
          <tbody>
            {rows.map((r, idx) => {
              const itmCall = spotNum > 0 && r.strike < spotNum
              const itmPut = spotNum > 0 && r.strike > spotNum
              const callLive = r.call ? liveByInsCode.get(r.call.ins_code) : undefined
              const putLive = r.put ? liveByInsCode.get(r.put.ins_code) : undefined

              return (
                <motion.tr
                  key={r.strike}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: Math.min(idx * 0.01, 0.2) }}
                  className="group odd:bg-[var(--table-row-alt)] hover:bg-[var(--surface-3)]"
                >
                  <td className="overflow-hidden border-b border-[var(--border)] px-2 py-1.5 text-center">
                    {r.call ? (
                      <span
                        onClick={() => onSelect(r.call!)}
                        className="block cursor-pointer truncate transition-colors hover:text-[var(--accent)]"
                        title={r.call.full_name || r.call.name}
                        style={{ color: itmCall ? 'var(--call)' : 'var(--text-2)' }}
                      >
                        {faDigits(r.call.name)}
                      </span>
                    ) : (
                      <span className="text-[var(--text-4)]">—</span>
                    )}
                  </td>
                  {hasLive && (
                    <>
                      <td className="border-b border-[var(--border)] py-1.5 text-center text-[var(--text-2)]">
                        {callLive ? faNum(callLive.last_price) : ''}
                      </td>
                      <td className="border-b border-[var(--border)] py-1.5 text-center" style={{ color: callLive ? 'var(--pos)' : undefined }}>
                        {callLive ? faNum(callLive.bid_price) : ''}
                      </td>
                      <td className="border-b border-[var(--border)] py-1.5 text-center" style={{ color: callLive ? 'var(--neg)' : undefined }}>
                        {callLive ? faNum(callLive.ask_price) : ''}
                      </td>
                    </>
                  )}
                  <td
                    className="border-b border-[var(--border)] py-1.5 text-center font-semibold"
                    style={{ background: 'var(--accent-2-soft)', color: 'var(--accent-2)' }}
                  >
                    {faNum(r.strike)}
                  </td>
                  {hasLive && (
                    <>
                      <td className="border-b border-[var(--border)] py-1.5 text-center" style={{ color: putLive ? 'var(--neg)' : undefined }}>
                        {putLive ? faNum(putLive.ask_price) : ''}
                      </td>
                      <td className="border-b border-[var(--border)] py-1.5 text-center" style={{ color: putLive ? 'var(--pos)' : undefined }}>
                        {putLive ? faNum(putLive.bid_price) : ''}
                      </td>
                      <td className="border-b border-[var(--border)] py-1.5 text-center text-[var(--text-2)]">
                        {putLive ? faNum(putLive.last_price) : ''}
                      </td>
                    </>
                  )}
                  <td className="overflow-hidden border-b border-[var(--border)] px-2 py-1.5 text-center">
                    {r.put ? (
                      <span
                        onClick={() => onSelect(r.put!)}
                        className="block cursor-pointer truncate transition-colors hover:text-[var(--accent)]"
                        title={r.put.full_name || r.put.name}
                        style={{ color: itmPut ? 'var(--put)' : 'var(--text-2)' }}
                      >
                        {faDigits(r.put.name)}
                      </span>
                    ) : (
                      <span className="text-[var(--text-4)]">—</span>
                    )}
                  </td>
                </motion.tr>
              )
            })}
            {!rows.length && (
              <tr>
                <td colSpan={hasLive ? 9 : 5} className="py-10 text-center text-[var(--text-4)]">
                  قراردادی برای این سررسید یافت نشد
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
