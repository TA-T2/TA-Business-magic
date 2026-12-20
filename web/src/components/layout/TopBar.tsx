import { motion } from 'framer-motion'
import { LogoMark } from './Logo'
import { AnimatedNumber } from '../ui/AnimatedNumber'
import { useAuth } from '../../context/AuthContext'
import type { Instrument } from '../../types'
import { useMemo, useState } from 'react'
import { Activity, BarChart3, BookOpen, BriefcaseBusiness, Database, FlaskConical, Home, LogIn, Moon, Search, Sun, UserRound } from 'lucide-react'

type View = 'home' | 'overview' | 'terminal' | 'portfolio' | 'research' | 'data' | 'learn' | 'account'

interface Props {
  instruments: Instrument[]
  search: string
  onSearch: (v: string) => void
  theme: 'dark' | 'light'
  onToggleTheme: () => void
  view: View
  onViewChange: (v: View) => void
  onAuthOpen: () => void
  onSearchOpen: () => void
}

export function TopBar({ instruments, onSearch, theme, onToggleTheme, view, onViewChange, onAuthOpen, onSearchOpen }: Props) {
  const { user, logout } = useAuth()
  const stats = useMemo(() => {
    const calls = instruments.filter((i) => i.contract_type === 'call').length
    const puts = instruments.filter((i) => i.contract_type === 'put').length
    const underlyings = new Set(instruments.map((i) => i.underlying).filter(Boolean)).size
    return { total: instruments.length, calls, puts, underlyings }
  }, [instruments])
  const navItems = [
    {id:'home' as const,label:'خانه',icon:Home},
    {id:'overview' as const,label:'نبض بازار',icon:Activity},
    {id:'terminal' as const,label:'بازار و اسکرینر',icon:BarChart3},
    {id:'portfolio' as const,label:'پورتفولیو',icon:BriefcaseBusiness},
    {id:'research' as const,label:'معاملات جفتی',icon:FlaskConical},
    {id:'data' as const,label:'وضعیت داده',icon:Database},
    {id:'learn' as const,label:'راهنمای اختیار',icon:BookOpen},
    ...(user?[{id:'account' as const,label:'حساب من',icon:UserRound}]:[]),
  ]

  return (
    <header className="topbar-shell glass relative flex h-16 flex-shrink-0 items-center gap-2 overflow-hidden border-b px-2 sm:gap-5 sm:px-5">
      <div className="scan-line absolute inset-0 opacity-40" />

      <motion.div
        initial={{ opacity: 0, x: -8 }}
        animate={{ opacity: 1, x: 0 }}
        className="relative z-10 flex flex-shrink-0 items-center gap-2 sm:gap-3"
      >
        <motion.div className="brand-mark relative flex h-9 w-9 items-center justify-center rounded-xl sm:h-10 sm:w-10" whileHover={{rotate:-8,scale:1.06}}>
          <LogoMark size={24} />
        </motion.div>
        <div className="leading-tight">
          <div className="heading-brand text-base">اختیار</div>
          <div className="kicker hidden sm:block">تحلیل بازار اختیار</div>
        </div>
      </motion.div>

      <div className="relative z-10 hidden h-8 w-px flex-shrink-0 bg-gradient-to-b from-transparent via-[var(--border-strong)] to-transparent sm:block" />

      <nav className="nav-scroller relative z-10 flex min-w-0 flex-1 gap-1 overflow-x-auto sm:flex-initial sm:flex-shrink-0">
        {navItems.map(({id,label,icon:Icon}) => (
          <button
            key={id}
            onClick={() => onViewChange(id)}
            aria-label={label}
            title={label}
            className="nav-item rounded-lg px-2 py-1.5 text-[10px] font-medium transition-all sm:px-3 sm:text-[11px]"
            style={{
              background: view === id ? 'var(--surface-3)' : 'transparent',
              color: view === id ? 'var(--accent)' : 'var(--text-3)',
            }}
          >
            <Icon size={14}/><span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="relative z-10 hidden flex-1 items-center gap-7 overflow-hidden lg:flex">
        <StatItem label="قرارداد" value={stats.total} accent />
        <StatItem label="دارایی پایه" value={stats.underlyings} />
        <StatItem label="Call" value={stats.calls} color="var(--call)" dot />
        <StatItem label="Put" value={stats.puts} color="var(--put)" dot />
      </div>

      <div className="relative z-10 mr-auto flex items-center gap-1.5 sm:gap-2.5">
        <button onClick={() => { onSearch(''); onSearchOpen() }} className="header-search flex h-9 items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-2 text-right text-[11px] text-[var(--text-3)] transition hover:border-[var(--accent)] sm:w-40 sm:px-3 lg:w-52 xl:w-64"><Search size={15}/><span className="hidden flex-1 truncate sm:block">جست‌وجوی سریع نماد…</span><kbd className="hidden rounded border border-[var(--border)] px-1.5 py-0.5 font-mono text-[8px] xl:block">⌘K</kbd></button>
        <button
          onClick={onToggleTheme}
          className="hidden h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-3)] transition-all hover:border-[var(--border-strong)] hover:text-[var(--accent)] sm:flex"
          aria-label="toggle theme"
        >
          {theme === 'dark' ? <Sun size={15}/> : <Moon size={15}/>}
        </button>

        {user ? (
          <div className="flex items-center gap-2">
            <button
              onClick={() => onViewChange('account')}
              aria-label="پنل کاربری"
              className="flex h-9 w-9 items-center justify-center rounded-full text-[11px] font-bold"
              style={{ background: 'var(--brand-gradient)', color: 'var(--bg)' }}
              title={user.email}
            >
              {user.display_name.slice(0, 1).toUpperCase()}
            </button>
            <button
              onClick={logout}
              className="hidden text-[11px] text-[var(--text-3)] transition-colors hover:text-[var(--neg)] sm:block"
            >
              خروج
            </button>
          </div>
        ) : (
          <button
            onClick={onAuthOpen}
            className="flex flex-shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-2 text-[10px] font-bold text-[var(--bg)] sm:px-4 sm:text-[11px]"
            style={{ background: 'var(--brand-gradient)' }}
          >
            <span className="hidden sm:inline">ورود</span><LogIn size={14}/>
          </button>
        )}
      </div>
    </header>
  )
}

function StatItem({ label, value, accent, color, dot }: { label: string; value: number; accent?: boolean; color?: string; dot?: boolean }) {
  return (
    <div className="flex items-baseline gap-1.5 whitespace-nowrap">
      {dot && <span className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />}
      <span className="text-[11px] text-[var(--text-3)]">{label}</span>
      <span
        className="font-mono text-[13px] font-semibold"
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
    <div className="relative h-8 flex-shrink-0 overflow-hidden border-b border-[var(--border)]" style={{ background: 'var(--surface-1)' }}>
      <div className="pointer-events-none absolute inset-y-0 right-0 z-10 w-10 bg-gradient-to-l from-[var(--surface-1)] to-transparent" />
      <div className="pointer-events-none absolute inset-y-0 left-0 z-10 w-10 bg-gradient-to-r from-[var(--surface-1)] to-transparent" />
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
