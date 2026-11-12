import type { Instrument } from '../types'

export interface UnderlyingStats {
  underlying: string
  total: number
  calls: number
  puts: number
  callRatio: number
  nearestExpiry: number | null
  withStrike: number
}

export function aggregateByUnderlying(instruments: Instrument[]): UnderlyingStats[] {
  const map = new Map<string, UnderlyingStats>()
  for (const i of instruments) {
    if (!i.underlying) continue
    let s = map.get(i.underlying)
    if (!s) {
      s = { underlying: i.underlying, total: 0, calls: 0, puts: 0, callRatio: 0, nearestExpiry: null, withStrike: 0 }
      map.set(i.underlying, s)
    }
    s.total++
    if (i.contract_type === 'call') s.calls++
    else if (i.contract_type === 'put') s.puts++
    if (i.strike) s.withStrike++
    if (i.expiry_date && i.expiry_date >= todayInt()) {
      if (s.nearestExpiry == null || i.expiry_date < s.nearestExpiry) s.nearestExpiry = i.expiry_date
    }
  }
  for (const s of map.values()) {
    s.callRatio = s.total ? s.calls / s.total : 0
  }
  return [...map.values()].sort((a, b) => b.total - a.total)
}

function todayInt(): number {
  const d = new Date()
  return Number(`${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`)
}

export interface ExpiryGroup {
  expiry: number
  calls: number
  puts: number
}

export function groupByExpiry(instruments: Instrument[], underlying: string): ExpiryGroup[] {
  const map = new Map<number, ExpiryGroup>()
  for (const i of instruments) {
    if (i.underlying !== underlying) continue
    const e = i.expiry_date || 0
    let g = map.get(e)
    if (!g) {
      g = { expiry: e, calls: 0, puts: 0 }
      map.set(e, g)
    }
    if (i.contract_type === 'call') g.calls++
    else if (i.contract_type === 'put') g.puts++
  }
  return [...map.values()].sort((a, b) => a.expiry - b.expiry)
}
