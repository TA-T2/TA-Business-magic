import { motion } from 'framer-motion'
import { useDivergence } from '../../hooks/useApi'
import { Skeleton } from '../ui/Skeleton'
import type { DivergenceFlag } from '../../types'
import { faNum } from '../../lib/format'

const FLAG_META: Record<DivergenceFlag, { label: string; color: string; icon: string }> = {
  normal: { label: 'همسو با دارایی پایه', color: 'var(--pos)', icon: '✓' },
  lagging: { label: 'عقب‌مانده از دارایی پایه', color: 'var(--accent-2)', icon: '◷' },
  inverse: { label: 'خلاف جهت مورد انتظار', color: 'var(--neg)', icon: '⚠' },
  insufficient_data: { label: 'داده کافی نیست', color: 'var(--text-3)', icon: '—' },
}

export function DivergenceCard({ insCode }: { insCode: string }) {
  const { data, isLoading, isError } = useDivergence(insCode)

  if (isLoading) {
    return (
      <div className="glass glass-top-accent rounded-2xl p-4">
        <Skeleton className="h-20 w-full" />
      </div>
    )
  }

  if (isError || !data || !data.has_data) {
    return null // nothing meaningful to show — quietly omit rather than clutter with an empty box
  }

  const meta = FLAG_META[data.flag]
  const isAlert = data.flag === 'lagging' || data.flag === 'inverse'

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass glass-top-accent overflow-hidden rounded-2xl"
      style={isAlert ? { boxShadow: `0 0 0 1px ${meta.color}40, var(--shadow-card)` } : undefined}
    >
      <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3">
        <span className="kicker">مقایسه با دارایی پایه ({data.underlying})</span>
        <span
          className="flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold"
          style={{ background: `${meta.color}22`, color: meta.color }}
        >
          {meta.icon} {meta.label}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-6 px-4 py-4">
        <MoveStat label={`دارایی پایه (${data.days_compared} روز)`} pct={data.underlying_pct} />
        <div className="h-8 w-px bg-[var(--border)]" />
        <MoveStat label="این قرارداد" pct={data.option_pct} />
      </div>

      <p className="border-t border-[var(--border)] px-4 py-3 text-[12px] leading-relaxed text-[var(--text-2)]">
        {data.message}
      </p>
    </motion.div>
  )
}

function MoveStat({ label, pct }: { label: string; pct: number }) {
  const color = pct > 0 ? 'var(--pos)' : pct < 0 ? 'var(--neg)' : 'var(--text-3)'
  return (
    <div>
      <div className="mb-1 text-[10px] text-[var(--text-3)]">{label}</div>
      <div className="font-mono text-lg font-bold" style={{ color }}>
        {pct > 0 ? '+' : ''}
        {faNum(pct, 2)}٪
      </div>
    </div>
  )
}
