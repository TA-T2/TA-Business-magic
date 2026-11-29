export function faNum(n: number | null | undefined, digits = 0): string {
  if (n == null || Number.isNaN(n)) return '—'
  return n.toLocaleString('fa-IR', { minimumFractionDigits: digits, maximumFractionDigits: digits })
    .replaceAll('٬', ',')
    .replaceAll('٫', '.')
}

export function faPercent(n: number | null | undefined, digits = 1, sign = false): string {
  if (n == null || Number.isNaN(n)) return '—'
  return `${sign && n > 0 ? '+' : ''}${faNum(n, digits)}٪`
}

export function faDate(dateInt: number | null | undefined): string {
  if (!dateInt) return '—'
  const s = String(dateInt)
  if (s.length !== 8) return s
  return `${faDigits(s.slice(0, 4))}/${faDigits(s.slice(4, 6))}/${faDigits(s.slice(6, 8))}`
}

export function faDigits(value: string | number): string {
  return String(value).replace(/\d/g, (digit) => '۰۱۲۳۴۵۶۷۸۹'[Number(digit)])
}

export function timeOfDay(ts: string | null | undefined): string {
  if (!ts) return '—'
  return faDigits(ts.slice(11, 19))
}

export function daysUntil(expiryInt: number): number | null {
  if (!expiryInt) return null
  const s = String(expiryInt)
  const target = new Date(Number(s.slice(0, 4)), Number(s.slice(4, 6)) - 1, Number(s.slice(6, 8)))
  const diff = Math.ceil((target.getTime() - Date.now()) / 86_400_000)
  return diff
}
