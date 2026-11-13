import type { Candle, DivergenceInsight, Instrument, Tick, TickDatesInfo } from '../types'

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path)
  if (!res.ok) throw new Error(`${res.status} ${path}`)
  return res.json() as Promise<T>
}

export const api = {
  instruments: () => get<Instrument[]>('/api/instruments'),
  tickDates: (insCode: string) => get<TickDatesInfo>(`/api/ticks/${insCode}`),
  ticksForDate: (insCode: string, dateInt: number) =>
    get<Tick[]>(`/api/ticks/${insCode}/${dateInt}`),
  candles: (insCode: string, resolution: string) =>
    get<Candle[]>(`/api/candles/${insCode}?resolution=${resolution}`),
  divergence: (insCode: string) => get<DivergenceInsight>(`/api/insight/divergence/${insCode}`),
}
