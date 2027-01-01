import type {
  AuthUser,
  Candle,
  ChainPricing,
  DivergenceInsight,
  Instrument,
  LiveQuote,
  MarketQuote,
  UnderlyingQuote,
  PortfolioPosition,
  PortfolioResponse,
  Pricing,
  Tick,
  TickDatesInfo,
  UnderlyingCandle,
  RefreshStatus,
  DataCoverage,
  QualitySummary,
  ResearchRun,
  ResearchStudy,
  ResearchPairDetail,
  ResearchUniverseItem,
  ResearchAnalysisRequest,
  ResearchAnalysisResponse,
  OptionsPairGroup,
  OptionsPairAnalysis,
} from '../types'

const TOKEN_KEY = 'ekhtiar_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}
export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(init?.headers as Record<string, string> | undefined),
  }
  const res = await fetch(path, { ...init, headers })
  if (!res.ok) {
    let detail = `${res.status}`
    try {
      const body = await res.json()
      detail = body.detail || detail
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

const get = <T>(path: string) => request<T>(path)
const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined })
const del = <T>(path: string) => request<T>(path, { method: 'DELETE' })
const patch = <T>(path: string, body: unknown) =>
  request<T>(path, { method: 'PATCH', body: JSON.stringify(body) })

export const api = {
  instruments: () => get<Instrument[]>('/api/instruments'),
  tickDates: (insCode: string) => get<TickDatesInfo>(`/api/ticks/${insCode}`),
  ticksForDate: (insCode: string, dateInt: number) => get<Tick[]>(`/api/ticks/${insCode}/${dateInt}`),
  candles: (insCode: string, resolution: string) => get<Candle[]>(`/api/candles/${insCode}?resolution=${resolution}`),
  underlyingCandles: (symbol: string) => get<UnderlyingCandle[]>(`/api/underlying/${encodeURIComponent(symbol)}/candles`),
  divergence: (insCode: string) => get<DivergenceInsight>(`/api/insight/divergence/${insCode}`),
  refreshInstrument: (insCode: string) => post<RefreshStatus>(`/api/instruments/${insCode}/refresh`),
  refreshStatus: (insCode: string) => get<RefreshStatus>(`/api/instruments/${insCode}/refresh`),
  marketQuotes: () => get<MarketQuote[]>('/api/market/quotes'),
  underlyingQuotes: () => get<UnderlyingQuote[]>('/api/market/underlyings'),
  liveQuotes: () => get<LiveQuote[]>('/api/live/quotes'),
  refreshMarket: () => post<{ status: string; quotes: number }>('/api/market/refresh'),
  dataCoverage: () => get<DataCoverage>('/api/quality/coverage/all'),
  quality: (insCode: string) => get<QualitySummary>(`/api/quality/${insCode}`),

  liveQuote: (insCode: string) => get<LiveQuote>(`/api/live/quotes/${insCode}`),
  liveChain: (symbol: string) => get<LiveQuote[]>(`/api/underlying/${symbol}/live-chain`),
  pricing: (insCode: string) => get<Pricing>(`/api/pricing/${insCode}`),
  chainPricing: (symbol: string) => get<ChainPricing>(`/api/pricing/chain/${symbol}`),

  register: (email: string, password: string, display_name: string) =>
    post<{ token: string; user: AuthUser }>('/api/auth/register', { email, password, display_name }),
  login: (email: string, password: string) =>
    post<{ token: string; user: AuthUser }>('/api/auth/login', { email, password }),
  me: () => get<AuthUser>('/api/auth/me'),

  portfolio: (days = 30) => get<PortfolioResponse>(`/api/portfolio?days=${days}`),
  addPosition: (body: {
    ins_code: string
    side: 'long' | 'short'
    quantity: number
    entry_price: number
    entry_date?: string
    notes?: string
  }) => post<PortfolioPosition>('/api/portfolio', body),
  deletePosition: (id: number) => del<{ deleted: boolean }>(`/api/portfolio/${id}`),
  updatePositionWeight: (id: number, target_weight: number) =>
    patch<{ updated: boolean; target_weight: number }>(`/api/portfolio/${id}/weight`, { target_weight }),
  researchRuns: () => get<ResearchRun[]>('/api/research/runs'),
  researchStudies: () => get<ResearchStudy[]>('/api/research/studies'),
  researchPair: (studyId: string, symbolY: string, symbolX: string) =>
    get<ResearchPairDetail>(`/api/research/studies/${encodeURIComponent(studyId)}/pair?symbol_y=${encodeURIComponent(symbolY)}&symbol_x=${encodeURIComponent(symbolX)}`),
  researchUniverse: () => get<{ symbols: ResearchUniverseItem[]; count: number; min_observations: number }>('/api/research/universe'),
  analyzePair: (body: ResearchAnalysisRequest) => post<ResearchAnalysisResponse>('/api/research/analyze', body),
  optionsPairUniverse: () => get<{ groups: OptionsPairGroup[]; count: number }>('/api/research/options/universe'),
  analyzeOptionsPairs: (body: { underlying: string; expiry_date: number; call_codes: string[]; put_codes: string[]; estimation_days: 120 | 60 | 20; signal_days: 30 | 20; strategy: 'single' | 'staged' }) => post<OptionsPairAnalysis>('/api/research/options/analyze', body),
}

export { ApiError }
