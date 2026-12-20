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
import { HomePage } from './components/home/HomePage'
import { SearchPalette } from './components/search/SearchPalette'
import { AccountPage } from './components/account/AccountPage'
import { MarketOverview } from './components/overview/MarketOverview'
import { DataStatusPage } from './components/data/DataStatusPage'
import { OptionsGuide } from './components/learn/OptionsGuide'
import { ResearchPage } from './components/research/ResearchPage'
import type { Instrument } from './types'

type View = 'home' | 'overview' | 'terminal' | 'portfolio' | 'research' | 'data' | 'learn' | 'account'

function AppInner() {
  const { data: instruments, isLoading, isError } = useInstruments()
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<Instrument | null>(null)
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')
  const [view, setView] = useState<View>('home')
  const [searchOpen, setSearchOpen] = useState(false)
  const [authOpen, setAuthOpen] = useState(false)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault(); setSearchOpen(true)
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])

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

  function handleViewChange(next: View) {
    if (next === 'terminal') setSelected(null)
    setView(next)
  }

  return (
    <div className="relative flex h-screen flex-col overflow-hidden">
      <div className="ambient-bg"><div className="grid-field"/><div className="ambient-beam"/><div className="ambient-noise"/></div>
      <div className="relative z-10 flex h-full flex-col overflow-hidden">
        <TopBar
          instruments={list}
          search={search}
          onSearch={setSearch}
          theme={theme}
          onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
          view={view}
          onViewChange={handleViewChange}
          onAuthOpen={() => setAuthOpen(true)}
          onSearchOpen={() => setSearchOpen(true)}
        />
        <Ticker instruments={list} />

        <div className="flex min-h-0 flex-1 flex-col md:flex-row">
          <main className="page-stage relative min-h-0 flex-1 overflow-hidden">
            {isLoading ? (
              <CenterMessage text="در حال بارگذاری بازار..." spin />
            ) : isError ? (
              <CenterMessage text="خطا در اتصال به سرور" />
            ) : view === 'home' ? (
              <HomePage instruments={list} onExplore={() => setView('terminal')} onLearn={() => setView('learn')} onSearch={(query = '') => { setSearch(query); setSearchOpen(true) }} />
            ) : view === 'portfolio' ? (
              <motion.div key="portfolio" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.15 }} className="h-full">
                <PortfolioPage instruments={list} onSelect={handleSelect} />
              </motion.div>
            ) : view === 'account' ? (
              <motion.div key="account" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="h-full"><AccountPage onPortfolio={() => setView('portfolio')} onMarket={() => handleViewChange('terminal')} /></motion.div>
            ) : view === 'overview' ? (
              <motion.div key="overview" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="h-full"><MarketOverview instruments={list} onSelect={handleSelect} onExplore={() => setView('terminal')} /></motion.div>
            ) : view === 'data' ? (
              <motion.div key="data" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="h-full"><DataStatusPage instruments={list} /></motion.div>
            ) : view === 'research' ? (
              <motion.div key="research" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="h-full"><ResearchPage /></motion.div>
            ) : view === 'learn' ? (
              <motion.div key="learn" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="h-full"><OptionsGuide onExplore={() => setView('terminal')} /></motion.div>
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

          {view === 'terminal' && <NavPanel instruments={list} search={search} selected={selected} onSelect={handleSelect} />}
        </div>
      </div>

      {authOpen && <AuthModal onClose={() => setAuthOpen(false)} />}
      <SearchPalette open={searchOpen} instruments={list} initialQuery={search} onClose={() => { setSearchOpen(false); setSearch('') }} onSelect={handleSelect} />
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
