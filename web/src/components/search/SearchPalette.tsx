import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { Instrument } from '../../types'
import { faDate, faDigits, faNum } from '../../lib/format'

const UNDERLYING_ALIASES: Record<string, string> = {
  BMLT: 'وبملت بانک ملت', IKCO: 'خودرو ایران خودرو', TAMN: 'شستا تامین اجتماعی',
  FOLD: 'فملی ملی مس', FOLD1: 'فملی ملی مس', ZOBI: 'ذوب ذوب آهن',
}

function normalizeSearch(value: string) {
  return value.toLocaleLowerCase('fa-IR').replaceAll('ي', 'ی').replaceAll('ك', 'ک').replace(/[\s\-_/،.]+/g, '')
}

export function SearchPalette({ open, instruments, initialQuery, onClose, onSelect }: {
  open: boolean
  instruments: Instrument[]
  initialQuery?: string
  onClose: () => void
  onSelect: (instrument: Instrument) => void
}) {
  const [query, setQuery] = useState(initialQuery ?? '')
  const [kind, setKind] = useState<'all' | 'call' | 'put'>('all')
  const [activeIndex, setActiveIndex] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (open) {
      setQuery(initialQuery ?? '')
      setActiveIndex(0)
      requestAnimationFrame(() => input.current?.focus())
    }
  }, [open, initialQuery])
  useEffect(() => {
    const key = (event: KeyboardEvent) => event.key === 'Escape' && onClose()
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [onClose])

  const hits = useMemo(() => {
    const q = normalizeSearch(query.trim())
    const source = kind === 'all' ? instruments : instruments.filter((item) => item.contract_type === kind)
    const ranked = source.map((item) => {
      const alias = UNDERLYING_ALIASES[item.underlying?.toUpperCase()] ?? ''
      const haystack = normalizeSearch(`${item.name} ${item.full_name ?? ''} ${item.underlying} ${alias} ${item.name_en ?? ''} ${item.ins_code}`)
      const index = haystack.indexOf(q)
      return { item, score: !q ? (item.is_active ? 0 : 10) : index < 0 ? 9999 : index + (item.is_active ? 0 : 20) }
    })
    return ranked.filter((x) => x.score < 9999).sort((a, b) => a.score - b.score).slice(0, 40).map((x) => x.item)
  }, [instruments, query, kind])

  function choose(item: Instrument | undefined) {
    if (!item) return
    onSelect(item)
    onClose()
  }

  return <AnimatePresence>{open && (
    <motion.div className="fixed inset-0 z-50 flex items-start justify-center bg-black/65 px-4 pt-[10vh] backdrop-blur-md" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={onClose}>
      <motion.div className="search-shell w-full max-w-3xl overflow-hidden rounded-[24px]" initial={{ y: -18, scale: .97 }} animate={{ y: 0, scale: 1 }} exit={{ y: -12, scale: .98 }} onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-[var(--border)] px-5 py-4">
          <span className="text-xl text-[var(--accent)]">⌕</span>
          <input ref={input} value={query} onChange={(e) => { setQuery(e.target.value); setActiveIndex(0) }} onKeyDown={(event) => {
            if (event.key === 'ArrowDown') { event.preventDefault(); setActiveIndex((i) => Math.min(i + 1, hits.length - 1)) }
            if (event.key === 'ArrowUp') { event.preventDefault(); setActiveIndex((i) => Math.max(i - 1, 0)) }
            if (event.key === 'Enter') { event.preventDefault(); choose(hits[activeIndex]) }
          }} placeholder="نماد، دارایی پایه، نام قرارداد یا insCode…" className="min-w-0 flex-1 bg-transparent text-base text-[var(--text-1)] outline-none placeholder:text-[var(--text-4)]" />
          <kbd className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1 font-mono text-[10px] text-[var(--text-3)]">ESC</kbd>
        </div>
        <div className="flex items-center gap-1.5 border-b border-[var(--border)] px-4 py-2">
          {(['all', 'call', 'put'] as const).map((value) => <button key={value} onClick={() => { setKind(value); setActiveIndex(0) }} className="rounded-full border px-3 py-1 text-[10px] transition" style={{borderColor:kind===value?'var(--accent)':'var(--border)',color:kind===value?'var(--accent)':'var(--text-3)',background:kind===value?'var(--accent-soft)':'transparent'}}>{value === 'all' ? 'همه قراردادها' : value === 'call' ? 'اختیار خرید' : 'اختیار فروش'}</button>)}
          <span className="mr-auto font-mono text-[9px] text-[var(--text-4)]">{hits.length} نتیجه برتر</span>
        </div>
        <div className="max-h-[62vh] overflow-y-auto p-2">
          {hits.map((item, index) => (
            <button key={item.ins_code} onMouseEnter={() => setActiveIndex(index)} onClick={() => choose(item)} className={`group grid w-full grid-cols-[auto_1fr_auto] items-center gap-3 rounded-xl px-3 py-2.5 text-right transition ${activeIndex === index ? 'bg-[var(--surface-3)]' : 'hover:bg-[var(--surface-2)]'}`}>
              <span className="flex h-9 w-9 items-center justify-center rounded-xl text-[10px] font-black" style={{ color: item.contract_type === 'call' ? 'var(--call)' : 'var(--put)', background: item.contract_type === 'call' ? 'var(--call-soft)' : 'var(--put-soft)' }}>{item.contract_type === 'call' ? 'C' : 'P'}</span>
              <span className="min-w-0"><b className="block text-sm text-[var(--text-1)]">{faDigits(item.name)}</b><small className="block truncate text-[10px] text-[var(--text-3)]">{faDigits(item.full_name || item.underlying || 'دارایی پایه مشخص نشده')} · سررسید {faDate(item.expiry_date)}</small></span>
              <span className="text-left font-mono"><b className="block text-xs text-[var(--text-2)]">{faNum(item.strike)}</b><small className="text-[9px] text-[var(--text-4)]">{item.is_active ? 'زنده' : `#${index + 1}`}</small></span>
            </button>
          ))}
          {!hits.length && <div className="py-16 text-center text-sm text-[var(--text-3)]">نمادی با این عبارت پیدا نشد</div>}
        </div>
        <div className="flex gap-4 border-t border-[var(--border)] px-5 py-2 font-mono text-[9px] text-[var(--text-4)]"><span>↑↓ حرکت</span><span>Enter انتخاب</span><span>Esc بستن</span></div>
      </motion.div>
    </motion.div>
  )}</AnimatePresence>
}
