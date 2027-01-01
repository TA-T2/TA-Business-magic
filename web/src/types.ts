export interface Instrument {
  ins_code: string
  name: string
  name_en: string
  full_name?: string
  underlying: string
  contract_type: 'call' | 'put' | 'unknown'
  strike: number
  expiry_date: number
  lot_size: number
  is_active: boolean
}

export interface ResearchRun {
  run_id: string
  symbols: string[]
  split_date: string
  metrics: { total_return: number; annual_return: number; sharpe: number; max_drawdown: number; trade_count: number; win_rate: number }
  cointegration: { adf_stat: number; beta: number; half_life: number; stationary_5pct: boolean }
  sensitivity: Array<{ lookback: number; entry_z: number; total_return: number; max_drawdown: number; sharpe: number }>
}

export interface ResearchStudy {
  study_id: string
  split_date: string
  candidates_found: number
  evaluated: number
  positive_oos_count: number
  positive_oos_rate: number
  average_oos_return: number
  median_oos_return?: number
  best_oos_return?: number
  worst_oos_return?: number
  average_sharpe?: number
  median_max_drawdown?: number
  median_trade_count?: number
  portfolio_scenarios?: Record<string, { total_return: number; sharpe: number; max_drawdown: number; annual_return?: number; annual_volatility?: number }>
  adaptive_scenarios?: Record<string, { total_return: number; sharpe: number; max_drawdown: number; annual_return?: number; annual_volatility?: number }>
  adaptive_config?: { top_k?: number; rebalance_days?: number; validation_days?: number; weighting?: string; max_pair_weight?: number; selection_uses_oos?: boolean; annual_borrow_rate?: number; moderate_borrow_rate?: number }
  portfolio_periods?: Record<string, { net_return: number; gross_return: number; observations: number }>
  portfolio_regimes?: Record<string, { net_return: number; gross_return: number; observations: number }>
  filters?: { min_volume_percentile?: number; fdr_alpha?: number | null; peer_correlation?: number | null; peer_definition?: string }
  evaluated_pairs: Array<{
    candidate: { symbol_y: string; symbol_x: string; correlation?: number; recent_correlation?: number; coint_p_value?: number | null }
    metrics: { total_return: number; sharpe: number; max_drawdown: number; trade_count: number; win_rate?: number }
    scenarios?: Record<string, { total_return: number; sharpe: number; max_drawdown: number; trade_count?: number }>
    verdict: Record<string, unknown>
  }>
  failures: Array<{ pair: string[]; error: string }>
  note: string
}

export interface ResearchPairDetail {
  symbols: string[]
  split_date: string
  alpha: number
  beta: number
  adf_stat: number
  p_value: number | null
  half_life: number
  observations: number
  test_method: string
  borrow_rate: number
  trades: Array<{ entry_date: string; exit_date: string; side: number; reason: string; net_return: number }>
  points: Array<{ date: string; y: number | null; x: number | null; spread: number; zscore: number | null; position: number; gross_equity: number; net_equity: number; beta: number; rolling_beta?: number | null; rolling_corr?: number | null }>
}

export interface ResearchUniverseItem {
  symbol: string
  start_date: string
  end_date: string
  observations: number
}

export interface ResearchAnalysisRequest {
  symbol_y: string
  symbol_x: string
  start_date?: string
  end_date?: string
  beta_mode: 'auto' | 'manual'
  beta_method: 'ols' | 'tls' | 'returns_beta' | 'median'
  horizon_mode: 'preset' | 'custom' | 'max_available'
  custom_horizons: number[]
  manual_beta?: number
  algorithm: 'static_mean_reversion' | 'rolling_beta' | 'bollinger' | 'momentum'
  horizons: number[]
  lookback: number
  entry_z: number
  exit_z: number
  stop_z: number
  max_holding_days: number
  borrow_rate: number
  commission_bps: number
  slippage_bps: number
}

export interface ResearchAnalysisResponse extends ResearchPairDetail {
  analysis_start: string
  analysis_end: string
  availability: { start_date: string; end_date: string; observations: number; overlap_observations: number; coverage: number }
  beta_mode: 'auto' | 'manual'
  beta_method: 'ols' | 'tls' | 'returns_beta' | 'median'
  horizon_mode: 'preset' | 'custom' | 'max_available'
  algorithm: 'static_mean_reversion' | 'rolling_beta' | 'bollinger' | 'momentum'
  p_value_display?: string | null
  p_value_underflow?: boolean
  critical_1pct: number | null
  critical_5pct: number | null
  critical_10pct: number | null
  stationary_5pct: boolean
  config: Record<string, number | boolean>
  metrics: { total_return: number; annual_return: number; annual_volatility: number; sharpe: number; max_drawdown: number; trade_count: number; win_rate: number; average_trade: number; average_holding_days: number }
  quality: { y_observations: number; x_observations: number; overlap_observations: number; coverage: number; sufficient_for_analysis: boolean; minimum_required: number; recent_60_observations: number; recent_180_observations: number }
  relationship: { return_correlation: number | null; recent_return_correlation: number | null; full_beta: number; recent_beta: number | null; beta_change_pct: number | null; current_zscore: number | null; spread_trend_full: number | null; spread_trend_recent: number | null; recent_volatility: number; full_volatility: number; stability: string }
  horizons: Array<{ days: number; sufficient: boolean; start_date: string; end_date: string; observations: number; beta?: number; adf_stat?: number; p_value?: number | null; p_value_display?: string | null; stationary_5pct?: boolean; half_life?: number; correlation?: number | null; metrics?: { total_return: number; annual_return: number; annual_volatility: number; sharpe: number; max_drawdown: number; trade_count: number; win_rate: number; average_trade: number; average_holding_days: number } }>
}

export interface OptionsPairContract { ins_code: string; symbol: string; strike: number; has_daily_file: boolean }
export interface OptionsPairGroup { underlying: string; expiry_date: number; calls: OptionsPairContract[]; puts: OptionsPairContract[] }
export interface OptionsPairPoint { date: string; zscore: number | null; spread: number; mean: number; std: number; upper_1: number; lower_1: number; upper_2: number; lower_2: number; upper_3: number; lower_3: number; call_price: number; put_price: number; position: number; stage: number; budget_used: number; equity: number; signal: string }
export interface OptionsPairTrade { entry_date: string; exit_date: string; side: number; stages: number; holding_days: number; net_return: number; max_budget_used: number; reason: string }
export interface OptionsPairStrategy { strategy: 'single' | 'staged'; trades: OptionsPairTrade[]; metrics: { cycles: number; open_cycles: number; average_holding_days: number; average_budget_used: number; total_return: number; win_rate: number }; points: OptionsPairPoint[] }
export interface OptionsPairResult { call_code: string; put_code: string; observations: number; minimum_required: number; sufficient: boolean; status: string; reason: string; alpha?: number; beta?: number; level_call_p?: number | null; level_put_p?: number | null; diff_call_p?: number | null; diff_put_p?: number | null; cadf?: { adf_stat: number | null; p_value: number | null; p_value_display?: string | null; critical_1pct: number | null; critical_5pct: number | null; critical_10pct: number | null; test_method: string }; valid_for_signal?: boolean; start_date?: string; end_date?: string; selected_strategy?: 'single' | 'staged'; strategies: { single: OptionsPairStrategy; staged: OptionsPairStrategy }; selected?: OptionsPairStrategy }
export interface OptionsPairAnalysis { underlying: string; expiry_date: number; estimation_days: number; signal_days: number; strategy: 'single' | 'staged'; call_count: number; put_count: number; pair_count: number; valid_count: number; pairs: OptionsPairResult[] }

export interface MarketQuote {
  ins_code: string
  symbol: string
  name: string
  last_price: number
  close_price: number
  yesterday_price: number
  first_price: number
  high_price: number
  low_price: number
  volume: number
  trades: number
  value: number
  eps: number
  pe: number | null
  bid_price: number
  bid_volume: number
  ask_price: number
  ask_volume: number
  updated_at: string
}

export interface UnderlyingQuote {
  underlying: string
  name: string
  ins_code: string
  market_symbol: string | null
  last_price: number | null
  close_price: number | null
  yesterday_price: number | null
  volume: number | null
  value: number | null
  updated_at: string | null
}

export interface RefreshStatus {
  status: 'idle' | 'queued' | 'running' | 'completed' | 'failed'
  crawled?: number
  skipped?: number
  failed?: number
  cleaned?: number
  detail?: string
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

export interface UnderlyingCandle {
  date: string
  open: number
  high: number
  low: number
  close: number
  volume: number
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
  raw_days: number
  clean_days: number
  days_with_data: number
  coverage_pct: number
  total_ticks: number
  daily_audited: boolean
  daily_traded_days: number
  daily_indexed_days: number
  daily_corrupt: boolean
  tick_expected_days: number
  tick_audited_days: number
  tick_confirmed_empty_days: number
  tick_coverage_pct: number
  daily_status: 'has_trades' | 'no_reported_trades' | 'not_audited' | 'corrupt'
  [key: string]: unknown
}

export interface DataCoverage {
  total_instruments: number
  audited: number
  with_trades: number
  without_reported_trades: number
  corrupt: number
  missing: number
  coverage_pct: number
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

export interface LiveQuote {
  ins_code: string
  contract_type: 'call' | 'put'
  pair_ins_code: string
  underlying_ins_code: string
  underlying_name: string
  underlying_price: number
  strike: number
  expiry_date: number
  remained_days: number
  last_price: number
  close_price: number
  prev_close: number
  open_interest: number
  bid_price: number
  bid_vol: number
  ask_price: number
  ask_vol: number
  volume: number
  trades: number
  updated_at: string
}

export interface Pricing {
  ins_code: string
  spot: number
  strike: number
  market_price: number
  days_to_expiry: number
  risk_free_rate: number
  implied_vol: number | null
  theoretical_price?: number
  binomial_price?: number
  model_gap_pct?: number | null
  delta?: number
  gamma?: number
  theta?: number
  vega?: number
  rho?: number
  note?: string
  valuation_date?: number | null
  data_source?: 'live' | 'historical_close'
  strategies?: Array<{ key: string; title: string; score: number; reason: string; risk: string }>
}

export interface ChainPricingRow {
  ins_code: string
  contract_type: 'call' | 'put'
  strike: number
  expiry_date: number
  market_price: number
  implied_vol: number | null
  delta: number
  gamma: number
  theta: number
  vega: number
}

export interface ChainPricing {
  spot: number
  contracts: ChainPricingRow[]
}

export interface AuthUser {
  id: number
  email: string
  display_name: string
}

export interface PortfolioPosition {
  id: number
  ins_code: string
  name: string
  contract_type: string
  underlying: string
  strike: number
  expiry_date: number
  side: 'long' | 'short'
  quantity: number
  lot_size: number
  entry_price: number
  entry_date: string
  notes: string
  target_weight: number
  current_price: number | null
  price_source: 'live' | 'historical' | 'unavailable'
  price_updated_at: string | null
  pnl: number | null
  pnl_pct: number | null
  cost_basis: number
  market_value: number | null
}

export interface PortfolioResponse {
  positions: PortfolioPosition[]
  performance: {
    days: number
    points: Array<{ date: string; pnl: number; market_value: number; return_pct: number }>
    pnl_change: number
    return_change_pct: number
  }
  summary: {
    total_positions: number
    total_pnl: number
    total_cost_basis: number
    total_market_value: number
    return_pct: number
    win_rate: number
    live_positions: number
    historical_positions: number
    valued_positions: number
  }
}
