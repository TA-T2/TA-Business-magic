export function faNum(n: number | null | undefined, digits = 0): string {
  if (n == null || Number.isNaN(n)) return '—'
  return n.toLocaleString('fa-IR', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

export function faDate(dateInt: number | null | undefined): string {
  if (!dateInt) return '—'
  const s = String(dateInt)
  if (s.length !== 8) return s
  return `${s.slice(0, 4)}/${s.slice(4, 6)}/${s.slice(6, 8)}`
}

export function timeOfDay(ts: string | null | undefined): string {
  if (!ts) return '—'
  return ts.slice(11, 19)
}

export function daysUntil(expiryInt: number): number | null {
  if (!expiryInt) return null
  const s = String(expiryInt)
  const target = new Date(Number(s.slice(0, 4)), Number(s.slice(4, 6)) - 1, Number(s.slice(6, 8)))
  const diff = Math.ceil((target.getTime() - Date.now()) / 86_400_000)
  return diff
}
