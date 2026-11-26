import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Instrument } from '../../types'
import { faDate, faNum } from '../../lib/format'

export function SearchPalette({ open, instruments, initialQuery, onClose, onSelect }: {
  open: boolean
  instruments: Instrument[]
  initialQuery?: string
  onClose: () => void
  onSelect: (instrument: Instrument) => void
}) {
  const [query, setQuery] = useState(initialQuery ?? '')
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (open) {
      setQuery(initialQuery ?? '')
      requestAnimationFrame(() => input.current?.focus())
    }
  }, [open, initialQuery])
  useEffect(() => {
    const key = (event: KeyboardEvent) => event.key === 'Escape' && onClose()
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [onClose])

  const hits = useMemo(() => {
    const q = query.trim().toLocaleLowerCase('fa-IR').replace(/\s+/g, '')
    const ranked = instruments.map((item) => {
      const haystack = `${item.name}${item.underlying}${item.name_en ?? ''}${item.ins_code}`.toLocaleLowerCase('fa-IR').replace(/\s+/g, '')
      const index = haystack.indexOf(q)
      return { item, score: !q ? (item.is_active ? 0 : 10) : index < 0 ? 9999 : index + (item.is_active ? 0 : 20) }
    })
    return ranked.filter((x) => x.score < 9999).sort((a, b) => a.score - b.score).slice(0, 40).map((x) => x.item)
  }, [instruments, query])

  return <AnimatePresence>{open && (
    <motion.div className="fixed inset-0 z-50 flex items-start justify-center bg-black/65 px-4 pt-[10vh] backdrop-blur-md" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={onClose}>
      <motion.div className="search-shell w-full max-w-3xl overflow-hidden rounded-[24px]" initial={{ y: -18, scale: .97 }} animate={{ y: 0, scale: 1 }} exit={{ y: -12, scale: .98 }} onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-[var(--border)] px-5 py-4">
          <span className="text-xl text-[var(--accent)]">⌕</span>
          <input ref={input} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="نماد، دارایی پایه، نام قرارداد یا insCode…" className="min-w-0 flex-1 bg-transparent text-base text-[var(--text-1)] outline-none placeholder:text-[var(--text-4)]" />
          <kbd className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1 font-mono text-[10px] text-[var(--text-3)]">ESC</kbd>
        </div>
        <div className="max-h-[62vh] overflow-y-auto p-2">
          {hits.map((item, index) => (
            <button key={item.ins_code} onClick={() => { onSelect(item); onClose() }} className="group grid w-full grid-cols-[auto_1fr_auto] items-center gap-3 rounded-xl px-3 py-2.5 text-right transition hover:bg-[var(--surface-3)]">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl text-[10px] font-black" style={{ color: item.contract_type === 'call' ? 'var(--call)' : 'var(--put)', background: item.contract_type === 'call' ? 'var(--call-soft)' : 'var(--put-soft)' }}>{item.contract_type === 'call' ? 'C' : 'P'}</span>
              <span className="min-w-0"><b className="block text-sm text-[var(--text-1)]">{item.name}</b><small className="block truncate text-[10px] text-[var(--text-3)]">{item.underlying || 'بدون دارایی پایه'} · سررسید {faDate(item.expiry_date)}</small></span>
              <span className="text-left font-mono"><b className="block text-xs text-[var(--text-2)]">{faNum(item.strike)}</b><small className="text-[9px] text-[var(--text-4)]">{item.is_active ? 'زنده' : `#${index + 1}`}</small></span>
            </button>
          ))}
          {!hits.length && <div className="py-16 text-center text-sm text-[var(--text-3)]">نمادی با این عبارت پیدا نشد</div>}
        </div>
      </motion.div>
    </motion.div>
  )}</AnimatePresence>
}
