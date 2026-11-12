import { motion } from 'framer-motion'
import { useMemo } from 'react'
import type { Instrument } from '../../types'
import { aggregateByUnderlying } from '../../lib/aggregate'
import { Heatmap } from '../heatmap/Heatmap'
import { faDate, faNum } from '../../lib/format'
import { AnimatedNumber } from '../ui/AnimatedNumber'

export function Dashboard({ instruments, onSelectUnderlying }: { instruments: Instrument[]; onSelectUnderlying: (u: string) => void }) {
  const stats = useMemo(() => aggregateByUnderlying(instruments), [instruments])

  const nearestExpiries = useMemo(
    () =>
      stats
        .filter((s) => s.nearestExpiry)
        .sort((a, b) => (a.nearestExpiry! - b.nearestExpiry!))
        .slice(0, 8),
    [stats],
  )

  const totalCalls = instruments.filter((i) => i.contract_type === 'call').length
  const totalPuts = instruments.filter((i) => i.contract_type === 'put').length

  return (
    <div className="flex h-full flex-col gap-5 overflow-y-auto p-6">
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between"
      >
        <div>
          <span className="kicker mb-1.5 block">Market Map</span>
          <h2 className="heading-brand text-2xl">نقشه بازار اختیار</h2>
          <p className="mt-1 max-w-md text-[12px] leading-relaxed text-[var(--text-3)]">
            اندازه هر کاشی برابر تعداد قرارداد است و رنگ آن، نسبت Call به Put را نشان می‌دهد.
          </p>
        </div>

        <div className="flex gap-2.5">
          <MiniStat label="دارایی پایه" value={stats.length} color="var(--accent)" />
          <MiniStat label="Call" value={totalCalls} color="var(--call)" />
          <MiniStat label="Put" value={totalPuts} color="var(--put)" />
        </div>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, scale: 0.98 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.08 }}
        className="glass glass-top-accent relative h-[440px] flex-shrink-0 overflow-hidden rounded-2xl p-2.5"
      >
        <Heatmap data={stats} onSelect={onSelectUnderlying} />
      </motion.div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Panel title="نزدیک‌ترین سررسیدها" icon="◷">
          <Rows>
            {nearestExpiries.map((s, idx) => (
              <Row key={s.underlying} idx={idx} onClick={() => onSelectUnderlying(s.underlying)}>
                <td className="py-2 pr-2 font-medium text-[var(--text-1)]">{s.underlying}</td>
                <td className="py-2 text-[var(--text-3)]">{faDate(s.nearestExpiry!)}</td>
                <td className="py-2 text-left text-[var(--text-3)]">{faNum(s.total)} قرارداد</td>
              </Row>
            ))}
          </Rows>
        </Panel>

        <Panel title="بیشترین تعداد قرارداد" icon="◆">
          <Rows>
            {stats.slice(0, 8).map((s, idx) => (
              <Row key={s.underlying} idx={idx} onClick={() => onSelectUnderlying(s.underlying)}>
                <td className="py-2 pr-2 font-medium text-[var(--text-1)]">{s.underlying}</td>
                <td className="py-2 text-[var(--text-3)]">
                  <span style={{ color: 'var(--call)' }}>{s.calls}C</span> / <span style={{ color: 'var(--put)' }}>{s.puts}P</span>
                </td>
                <td className="py-2 text-left font-semibold" style={{ color: 'var(--accent)' }}>
                  {faNum(s.total)}
                </td>
              </Row>
            ))}
          </Rows>
        </Panel>
      </div>
    </div>
  )
}

function MiniStat({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="glass flex min-w-[88px] flex-col items-center gap-0.5 rounded-xl px-4 py-2.5">
      <span className="font-mono text-base font-bold" style={{ color }}>
        <AnimatedNumber value={value} />
      </span>
      <span className="text-[10px] text-[var(--text-3)]">{label}</span>
    </div>
  )
}

function Panel({ title, icon, children }: { title: string; icon: string; children: React.ReactNode }) {
  return (
    <div className="glass glass-top-accent rounded-2xl p-4">
      <h3 className="mb-3 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-[var(--text-3)]">
        <span style={{ color: 'var(--accent)' }}>{icon}</span>
        {title}
      </h3>
      <table className="w-full font-mono text-xs">
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}

function Rows({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}

function Row({ idx, onClick, children }: { idx: number; onClick: () => void; children: React.ReactNode }) {
  return (
    <motion.tr
      initial={{ opacity: 0, x: -4 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: idx * 0.03 }}
      onClick={onClick}
      className="cursor-pointer border-b border-[var(--border)] transition-colors last:border-0 hover:bg-[var(--surface-2)]"
    >
      {children}
    </motion.tr>
  )
}
