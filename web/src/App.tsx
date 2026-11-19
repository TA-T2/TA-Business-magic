import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { TopBar, Ticker } from './components/layout/TopBar'
import { NavPanel } from './components/layout/NavPanel'
import { Dashboard } from './components/dashboard/Dashboard'
import { InstrumentDetail } from './components/instrument/InstrumentDetail'
import { PortfolioPage } from './components/portfolio/PortfolioPage'
import { AuthModal } from './components/auth/AuthModal'
import { AuthProvider } from './context/AuthContext'
import { useInstruments } from './hooks/useApi'
import type { Instrument } from './types'

type View = 'terminal' | 'portfolio'

function AppInner() {
  const { data: instruments, isLoading, isError } = useInstruments()
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Instrument | null>(null)
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')
  const [view, setView] = useState<View>('terminal')
  const [authOpen, setAuthOpen] = useState(false)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  const list = useMemo(() => instruments ?? [], [instruments])

  function handleSelectUnderlying(u: string) {
    const first = list.find((i) => i.underlying === u)
    if (first) {
      setSelected(first)
      setView('terminal')
    }
  }

  function handleSelect(i: Instrument) {
    setSelected(i)
    setView('terminal')
  }

  return (
    <div className="relative flex h-screen flex-col overflow-hidden">
      <div className="ambient-bg" />
      <div className="relative z-10 flex h-full flex-col overflow-hidden">
        <TopBar
          instruments={list}
          search={search}
          onSearch={setSearch}
          theme={theme}
          onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
          view={view}
          onViewChange={setView}
          onAuthOpen={() => setAuthOpen(true)}
        />
        <Ticker instruments={list} />

        <div className="flex min-h-0 flex-1 flex-col-reverse md:flex-row">
          <main className="relative min-h-0 flex-1 overflow-hidden">
            {isLoading ? (
              <CenterMessage text="در حال بارگذاری بازار..." spin />
            ) : isError ? (
              <CenterMessage text="خطا در اتصال به سرور" />
            ) : view === 'portfolio' ? (
              <motion.div key="portfolio" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.15 }} className="h-full">
                <PortfolioPage instruments={list} onSelect={handleSelect} />
              </motion.div>
            ) : selected ? (
              <motion.div key={selected.ins_code} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.15 }} className="h-full">
                <InstrumentDetail inst={selected} instruments={list} onSelect={setSelected} />
              </motion.div>
            ) : (
              <motion.div key="dashboard" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.15 }} className="h-full">
                <Dashboard instruments={list} onSelectUnderlying={handleSelectUnderlying} />
              </motion.div>
            )}
          </main>

          {view === 'terminal' && <NavPanel instruments={list} search={search} selected={selected} onSelect={setSelected} />}
        </div>
      </div>

      {authOpen && <AuthModal onClose={() => setAuthOpen(false)} />}
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppInner />
    </AuthProvider>
  )
}

function CenterMessage({ text, spin }: { text: string; spin?: boolean }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 text-[var(--text-3)]">
      {spin && (
        <div
          className="h-6 w-6 animate-spin rounded-full border-2 border-[var(--border)]"
          style={{ borderTopColor: 'var(--accent)' }}
        />
      )}
      <span className="text-xs">{text}</span>
    </div>
  )
}
