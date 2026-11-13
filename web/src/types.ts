export interface Instrument {
  ins_code: string
  name: string
  name_en: string
  underlying: string
  contract_type: 'call' | 'put' | 'unknown'
  strike: number
  expiry_date: number
  lot_size: number
}

export interface Candle {
  ts: string
  open: number
  high: number
  low: number
  close: number
  volume: number
  trades: number
}

export interface Tick {
  trade_id?: number
  ts_tehran: string
  ts_utc: string
  h_even: number
  price: number
  volume: number
}

export interface TickDatesInfo {
  ins_code: string
  clean_dates: number[]
  raw_dates: number[]
  clean_count: number
  raw_count: number
}

export interface QualitySummary {
  ins_code: string
  [key: string]: unknown
}

export type DivergenceFlag = 'normal' | 'lagging' | 'inverse' | 'insufficient_data'

export interface DivergenceInsight {
  ins_code: string
  underlying: string
  contract_type: string
  has_data: boolean
  underlying_pct: number
  option_pct: number
  days_compared: number
  flag: DivergenceFlag
  message: string
}
