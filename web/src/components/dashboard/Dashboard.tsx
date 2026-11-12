import { motion } from 'framer-motion'
import { useMemo } from 'react'
import type { Instrument } from '../../types'
import { aggregateByUnderlying } from '../../lib/aggregate'
import { Heatmap } from '../heatmap/Heatmap'
import { faDate, faNum } from '../../lib/format'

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

  return (
    <div className="flex h-full flex-col gap-4 overflow-y-auto p-5">
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
        <h2 className="mb-1 text-sm font-bold text-[var(--text-1)]">نقشه بازار اختیار</h2>
        <p className="text-[11px] text-[var(--text-3)]">
          اندازه هر کاشی = تعداد قرارداد آن دارایی پایه. رنگ = نسبت Call به Put. روی هر کاشی کلیک کنید.
        </p>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, scale: 0.98 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.1 }}
        className="h-[420px] flex-shrink-0 overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-2"
      >
        <Heatmap data={stats} onSelect={onSelectUnderlying} />
      </motion.div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Panel title="نزدیک‌ترین سررسیدها">
          <table className="w-full font-mono text-xs">
            <tbody>
              {nearestExpiries.map((s, idx) => (
                <motion.tr
                  key={s.underlying}
                  initial={{ opacity: 0, x: -4 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: idx * 0.03 }}
                  onClick={() => onSelectUnderlying(s.underlying)}
                  className="cursor-pointer hover:bg-[var(--surface-2)]"
                >
                  <td className="py-1.5 pr-2 text-[var(--text-1)]">{s.underlying}</td>
                  <td className="py-1.5 text-[var(--text-3)]">{faDate(s.nearestExpiry!)}</td>
                  <td className="py-1.5 text-left text-[var(--text-3)]">{faNum(s.total)} قرارداد</td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="بیشترین تعداد قرارداد">
          <table className="w-full font-mono text-xs">
            <tbody>
              {stats.slice(0, 8).map((s, idx) => (
                <motion.tr
                  key={s.underlying}
                  initial={{ opacity: 0, x: -4 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: idx * 0.03 }}
                  onClick={() => onSelectUnderlying(s.underlying)}
                  className="cursor-pointer hover:bg-[var(--surface-2)]"
                >
                  <td className="py-1.5 pr-2 text-[var(--text-1)]">{s.underlying}</td>
                  <td className="py-1.5 text-[var(--text-3)]">
                    <span style={{ color: 'var(--call)' }}>{s.calls}C</span> / <span style={{ color: 'var(--put)' }}>{s.puts}P</span>
                  </td>
                  <td className="py-1.5 text-left font-semibold text-[var(--accent)]">{faNum(s.total)}</td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>
    </div>
  )
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-4">
      <h3 className="mb-3 text-[11px] font-semibold uppercase tracking-wide text-[var(--text-3)]">{title}</h3>
      {children}
    </div>
  )
}
