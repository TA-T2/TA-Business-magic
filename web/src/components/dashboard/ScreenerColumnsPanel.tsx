import { useEffect, useMemo, useState } from 'react'
import { GripVertical, Pin, RotateCcw, Search, X } from 'lucide-react'

export interface ScreenerColumnMeta {
  id: string
  label: string
  group: string
}

interface Props {
  open: boolean
  columns: ScreenerColumnMeta[]
  order: string[]
  visible: string[]
  pinned: boolean
  onClose: () => void
  onToggle: (id: string) => void
  onMove: (from: number, to: number) => void
  onPinnedChange: (value: boolean) => void
  onReset: () => void
}

export function ScreenerColumnsPanel({ open, columns, order, visible, pinned, onClose, onToggle, onMove, onPinnedChange, onReset }: Props) {
  const [query, setQuery] = useState('')
  const [dragged, setDragged] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    const close = (event: KeyboardEvent) => event.key === 'Escape' && onClose()
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [open, onClose])

  const ordered = useMemo(() => order.map((id) => columns.find((column) => column.id === id)).filter(Boolean) as ScreenerColumnMeta[], [columns, order])
  const filtered = ordered.filter((column) => `${column.label} ${column.group}`.includes(query.trim()))

  if (!open) return null

  return <>
    <button className="column-panel-backdrop" aria-label="بستن تنظیمات ستون‌ها" onClick={onClose} />
    <aside id="screener-columns-panel" className="column-panel" aria-label="تنظیم ستون‌های اسکرینر">
      <header>
        <div><span>جدول را برای خودتان بچینید</span><h3>ستون‌های اسکرینر</h3></div>
        <button onClick={onClose} aria-label="بستن"><X size={16} /></button>
      </header>

      <div className="column-panel-search">
        <Search size={15} />
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="نام ستون را بنویسید…" autoFocus />
      </div>

      <div className="column-panel-hint"><span>{visible.length} ستون فعال از {columns.length} ستون</span><button onClick={onReset}><RotateCcw size={12}/> چیدمان پیش‌فرض</button></div>

      <div className="column-panel-list">
        {filtered.map((column) => {
          const position = order.indexOf(column.id)
          const checked = visible.includes(column.id)
          return <div
            key={column.id}
            className={`column-panel-row ${dragged === column.id ? 'dragging' : ''}`}
            draggable
            onDragStart={() => setDragged(column.id)}
            onDragEnd={() => setDragged(null)}
            onDragOver={(event) => event.preventDefault()}
            onDrop={() => {
              if (dragged && dragged !== column.id) onMove(order.indexOf(dragged), position)
              setDragged(null)
            }}
          >
            <span className="column-grip" aria-hidden="true"><GripVertical size={15}/></span>
            <button className={`column-toggle ${checked ? 'active' : ''}`} role="switch" aria-label={`نمایش ستون ${column.label}`} aria-checked={checked} onClick={() => onToggle(column.id)}><i /></button>
            <div><b>{column.label}</b><small className="column-group">{column.group}</small></div>
            <div className="column-move">
              <button disabled={position === 0} onClick={() => onMove(position, position - 1)} aria-label={`انتقال ${column.label} به بالا`}>↑</button>
              <button disabled={position === order.length - 1} onClick={() => onMove(position, position + 1)} aria-label={`انتقال ${column.label} به پایین`}>↓</button>
            </div>
          </div>
        })}
        {!filtered.length && <p className="column-panel-empty">ستونی با این نام پیدا نشد.</p>}
      </div>

      <footer>
        <div className="flex items-center gap-2"><Pin size={15}/><div><b>ستون نماد همیشه جلوی چشم</b><span>در اسکرول افقی، نام قرارداد کنار جدول می‌ماند.</span></div></div>
        <button className={`column-toggle ${pinned ? 'active' : ''}`} role="switch" aria-label="ثابت ماندن ستون نماد" aria-checked={pinned} onClick={() => onPinnedChange(!pinned)}><i /></button>
      </footer>
    </aside>
  </>
}
