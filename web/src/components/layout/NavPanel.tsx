import { motion } from 'framer-motion'
import { useMemo, useState } from 'react'
import type { Instrument } from '../../types'
import { aggregateByUnderlying, groupByExpiry } from '../../lib/aggregate'
import { faDate, faDigits, faNum } from '../../lib/format'

type Filter = 'all' | 'call' | 'put'
type Level = 'root' | 'underlying' | 'expiry'

interface Props {
  instruments: Instrument[]
  search: string
  selected: Instrument | null
  onSelect: (i: Instrument) => void
}

export function NavPanel({ instruments, search, selected, onSelect }: Props) {
  const [filter, setFilter] = useState<Filter>('all')
  const [level, setLevel] = useState<Level>('root')
  const [underlying, setUnderlying] = useState<string | null>(null)
  const [expiry, setExpiry] = useState<number | null>(null)

  const filtered = useMemo(
    () => (filter === 'all' ? instruments : instruments.filter((i) => i.contract_type === filter)),
    [instruments, filter],
  )

  const underlyingStats = useMemo(() => aggregateByUnderlying(filtered), [filtered])

  const searchHits = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (!q) return null
    return filtered
      .filter(
        (i) =>
          i.name.toLowerCase().includes(q) ||
          i.ins_code.includes(q) ||
          (i.underlying && i.underlying.toLowerCase().includes(q)),
      )
      .slice(0, 80)
  }, [filtered, search])

  const expiries = useMemo(
    () => (underlying ? groupByExpiry(filtered, underlying) : []),
    [filtered, underlying],
  )

  const contracts = useMemo(() => {
    if (!underlying || expiry == null) return []
    return filtered
      .filter((i) => i.underlying === underlying && i.expiry_date === expiry)
      .sort((a, b) => (a.strike || 0) - (b.strike || 0))
  }, [filtered, underlying, expiry])

  function drillUnderlying(u: string) {
    setUnderlying(u)
    setLevel('underlying')
  }
  function drillExpiry(e: number) {
    setExpiry(e)
    setLevel('expiry')
  }
  function goRoot() {
    setLevel('root')
    setUnderlying(null)
    setExpiry(null)
  }
  function goUnderlying() {
    setLevel('underlying')
    setExpiry(null)
  }

  return (
    <aside className="instrument-nav glass flex w-full flex-col overflow-hidden border-l md:w-72">
      <div className="flex gap-1 border-b border-[var(--border)] p-2">
        {(['all', 'call', 'put'] as Filter[]).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`flex-1 rounded-lg border py-1.5 text-[11px] font-medium transition-all ${
              filter === f
                ? 'border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]'
                : 'border-transparent text-[var(--text-3)] hover:border-[var(--border)] hover:text-[var(--text-2)]'
            }`}
          >
            {f === 'all' ? 'همه' : f === 'call' ? 'Call' : 'Put'}
          </button>
        ))}
      </div>

      {!searchHits && level !== 'root' && (
        <div className="flex items-center gap-1.5 border-b border-[var(--border)] px-3 py-2 text-[11px]">
          <button onClick={goRoot} className="text-[var(--text-3)] transition-colors hover:text-[var(--accent)]">
            همه دارایی‌ها
          </button>
          <span className="text-[var(--text-4)]">›</span>
          {level === 'underlying' ? (
            <span className="text-[var(--text-2)]">{underlying}</span>
          ) : (
            <>
              <button onClick={goUnderlying} className="text-[var(--text-3)] transition-colors hover:text-[var(--accent)]">
                {underlying}
              </button>
              <span className="text-[var(--text-4)]">›</span>
              <span className="text-[var(--text-2)]">{faDate(expiry!)}</span>
            </>
          )}
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-1.5">
        {searchHits ? (
            <div key="search">
              {searchHits.length === 0 ? (
                <EmptyState text="نتیجه‌ای یافت نشد" />
              ) : (
                searchHits.map((i, idx) => (
                  <ContractRow key={i.ins_code} inst={i} idx={idx} selected={selected?.ins_code === i.ins_code} onClick={() => onSelect(i)} />
                ))
              )}
            </div>
          ) : level === 'root' ? (
            <div key="root">
              {underlyingStats.map((s, idx) => (
                <motion.div
                  key={s.underlying}
                  initial={{ opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: Math.min(idx * 0.012, 0.3) }}
                  onClick={() => drillUnderlying(s.underlying)}
                  className="group flex cursor-pointer items-center gap-2.5 rounded-md border border-transparent px-2.5 py-1.5 transition-colors hover:border-[var(--border)] hover:bg-[var(--surface-2)]"
                >
                  <span
                    className="h-1.5 w-1.5 flex-shrink-0 rounded-full"
                    style={{
                      background:
                        s.calls && s.puts
                          ? `linear-gradient(135deg, var(--call) 50%, var(--put) 50%)`
                          : s.calls
                            ? 'var(--call)'
                            : 'var(--put)',
                    }}
                  />
                  <span className="flex-1 font-mono text-[12px] font-medium text-[var(--text-1)]">{faDigits(s.underlying)}</span>
                  <span className="rounded border border-[var(--border)] bg-[var(--surface-2)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-3)]">
                    {faNum(s.total)}
                  </span>
                  <span className="text-[9px] text-[var(--text-4)] transition-transform group-hover:-translate-x-0.5">‹</span>
                </motion.div>
              ))}
            </div>
          ) : level === 'underlying' ? (
            <div key="underlying">
              {expiries.map((e, idx) => (
                <motion.div
                  key={e.expiry}
                  initial={{ opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: Math.min(idx * 0.02, 0.3) }}
                  onClick={() => drillExpiry(e.expiry)}
                  className="flex cursor-pointer items-center gap-2 rounded-md border border-transparent px-2.5 py-1.5 transition-colors hover:border-[var(--border)] hover:bg-[var(--surface-2)]"
                >
                  <span className="flex-1 font-mono text-[12px] text-[var(--text-2)]">{faDate(e.expiry)}</span>
                  {e.calls > 0 && (
                    <span
                      className="rounded px-1.5 py-0.5 font-mono text-[10px]"
                      style={{ background: 'var(--call-soft)', color: 'var(--call)' }}
                    >
                      C {e.calls}
                    </span>
                  )}
                  {e.puts > 0 && (
                    <span
                      className="rounded px-1.5 py-0.5 font-mono text-[10px]"
                      style={{ background: 'var(--put-soft)', color: 'var(--put)' }}
                    >
                      P {e.puts}
                    </span>
                  )}
                </motion.div>
              ))}
            </div>
          ) : (
            <div key="expiry">
              {contracts.map((i, idx) => (
                <ContractRow key={i.ins_code} inst={i} idx={idx} selected={selected?.ins_code === i.ins_code} onClick={() => onSelect(i)} />
              ))}
            </div>
          )}
      </div>
    </aside>
  )
}

function ContractRow({ inst, idx, selected, onClick }: { inst: Instrument; idx: number; selected: boolean; onClick: () => void }) {
  const isCall = inst.contract_type === 'call'
  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: Math.min(idx * 0.012, 0.25) }}
      onClick={onClick}
      className={`flex cursor-pointer items-center gap-2 rounded-md border px-2.5 py-1.5 transition-colors ${
        selected ? 'border-[var(--border-strong)] bg-[var(--surface-3)]' : 'border-transparent hover:border-[var(--border)] hover:bg-[var(--surface-2)]'
      }`}
    >
      <span
        className="flex h-4 w-4 flex-shrink-0 items-center justify-center rounded text-[9px] font-bold"
        style={{
          background: isCall ? 'var(--call-soft)' : 'var(--put-soft)',
          color: isCall ? 'var(--call)' : 'var(--put)',
        }}
      >
        {isCall ? 'C' : 'P'}
      </span>
      <span className="flex-1 truncate text-[12px] font-medium text-[var(--text-1)]">{faDigits(inst.name)}</span>
      <span className="font-mono text-[11px] text-[var(--text-3)]">{inst.strike ? faNum(inst.strike) : '—'}</span>
    </motion.div>
  )
}

function EmptyState({ text }: { text: string }) {
  return <div className="p-6 text-center text-[11px] text-[var(--text-4)]">{text}</div>
}
