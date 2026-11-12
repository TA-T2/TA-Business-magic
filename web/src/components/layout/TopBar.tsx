import { motion } from 'framer-motion'
import { LogoMark } from './Logo'
import { AnimatedNumber } from '../ui/AnimatedNumber'
import type { Instrument } from '../../types'
import { useMemo, useState } from 'react'

interface Props {
  instruments: Instrument[]
  search: string
  onSearch: (v: string) => void
  theme: 'dark' | 'light'
  onToggleTheme: () => void
}

export function TopBar({ instruments, search, onSearch, theme, onToggleTheme }: Props) {
  const stats = useMemo(() => {
    const calls = instruments.filter((i) => i.contract_type === 'call').length
    const puts = instruments.filter((i) => i.contract_type === 'put').length
    const underlyings = new Set(instruments.map((i) => i.underlying).filter(Boolean)).size
    return { total: instruments.length, calls, puts, underlyings }
  }, [instruments])

  return (
    <header className="relative flex h-14 flex-shrink-0 items-center gap-5 border-b border-[var(--border)] bg-[var(--bg-elevated)] px-4">
      <div className="scan-line absolute inset-0 opacity-50" />

      <motion.div
        initial={{ opacity: 0, x: -8 }}
        animate={{ opacity: 1, x: 0 }}
        className="relative z-10 flex flex-shrink-0 items-center gap-2.5"
      >
        <LogoMark size={28} />
        <div className="leading-tight">
          <div className="text-sm font-bold tracking-wide text-[var(--text-1)]">اختیار</div>
          <div className="text-[10px] uppercase tracking-[0.15em] text-[var(--text-3)]">Options Terminal</div>
        </div>
      </motion.div>

      <div className="relative z-10 h-6 w-px flex-shrink-0 bg-[var(--border)]" />

      <div className="relative z-10 hidden flex-1 items-center gap-6 overflow-hidden md:flex">
        <StatItem label="قرارداد" value={stats.total} accent />
        <StatItem label="دارایی پایه" value={stats.underlyings} />
        <StatItem label="Call" value={stats.calls} color="var(--call)" />
        <StatItem label="Put" value={stats.puts} color="var(--put)" />
      </div>

      <div className="relative z-10 mr-auto flex items-center gap-2">
        <input
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          placeholder="جستجوی نماد یا insCode..."
          className="w-44 rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 text-xs text-[var(--text-1)] outline-none transition-colors placeholder:text-[var(--text-4)] focus:border-[var(--border-strong)] sm:w-56"
        />
        <button
          onClick={onToggleTheme}
          className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-md border border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-3)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--text-1)]"
          aria-label="toggle theme"
        >
          {theme === 'dark' ? '☀' : '☾'}
        </button>
      </div>
    </header>
  )
}

function StatItem({ label, value, accent, color }: { label: string; value: number; accent?: boolean; color?: string }) {
  return (
    <div className="flex items-baseline gap-1.5 whitespace-nowrap">
      <span className="text-[11px] text-[var(--text-3)]">{label}</span>
      <span
        className="font-mono text-xs font-medium"
        style={{ color: color ?? (accent ? 'var(--accent)' : 'var(--text-2)') }}
      >
        <AnimatedNumber value={value} />
      </span>
    </div>
  )
}

export function Ticker({ instruments }: { instruments: Instrument[] }) {
  const [sample] = useState(() => {
    const shuffled = [...instruments].sort(() => Math.random() - 0.5).slice(0, 14)
    return shuffled.map((i) => ({
      name: i.name,
      type: i.contract_type,
      strike: i.strike,
    }))
  })

  if (!sample.length) return null

  const items = [...sample, ...sample]

  return (
    <div className="relative h-8 flex-shrink-0 overflow-hidden border-b border-[var(--border)] bg-[var(--surface-1)]">
      <div className="ticker-track flex h-full w-max items-center gap-8 whitespace-nowrap px-4">
        {items.map((item, idx) => (
          <span key={idx} className="flex items-center gap-1.5 text-[11px]">
            <span
              className="h-1.5 w-1.5 rounded-full"
              style={{ background: item.type === 'put' ? 'var(--put)' : 'var(--call)' }}
            />
            <span className="text-[var(--text-2)]">{item.name}</span>
            <span className="font-mono text-[var(--text-4)]">{item.strike ? item.strike.toLocaleString('fa-IR') : '—'}</span>
          </span>
        ))}
      </div>
      <style>{`
        .ticker-track { animation: ticker-scroll 50s linear infinite; }
        @keyframes ticker-scroll { from { transform: translateX(0); } to { transform: translateX(-50%); } }
      `}</style>
    </div>
  )
}
