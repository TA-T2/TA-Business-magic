import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type { PortfolioResponse } from '../types'

export const useInstruments = () =>
  useQuery({ queryKey: ['instruments'], queryFn: api.instruments, staleTime: 60_000, refetchInterval: 2 * 60_000 })

export const useMarketQuotes = () =>
  useQuery({ queryKey: ['marketQuotes'], queryFn: api.marketQuotes, staleTime: 60_000, refetchInterval: 2 * 60_000 })

export const useUnderlyingQuotes = () =>
  useQuery({ queryKey: ['underlyingQuotes'], queryFn: api.underlyingQuotes, staleTime: 60_000, refetchInterval: 2 * 60_000 })

export const useLiveQuotes = () =>
  useQuery({ queryKey: ['liveQuotes'], queryFn: api.liveQuotes, staleTime: 30_000, refetchInterval: 60_000 })

export const useRefreshMarket = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.refreshMarket,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['marketQuotes'] })
      qc.invalidateQueries({ queryKey: ['underlyingQuotes'] })
    },
  })
}

export const useDataCoverage = () =>
  useQuery({ queryKey: ['dataCoverage'], queryFn: api.dataCoverage, staleTime: 30_000, refetchInterval: 30_000 })

export const useRefreshInstrument = (insCode?: string) => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.refreshInstrument(insCode!),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['tickDates', insCode] })
      qc.invalidateQueries({ queryKey: ['candles', insCode] })
    },
  })
}

export const useTickDates = (insCode?: string) =>
  useQuery({
    queryKey: ['tickDates', insCode],
    queryFn: () => api.tickDates(insCode!),
    enabled: !!insCode,
  })

export const useQuality = (insCode?: string) =>
  useQuery({ queryKey: ['quality', insCode], queryFn: () => api.quality(insCode!), enabled: !!insCode, retry: false })

export const useTicksForDate = (insCode?: string, dateInt?: number) =>
  useQuery({
    queryKey: ['ticks', insCode, dateInt],
    queryFn: () => api.ticksForDate(insCode!, dateInt!),
    enabled: !!insCode && !!dateInt,
  })

export const useCandles = (insCode?: string, resolution = '1D') =>
  useQuery({
    queryKey: ['candles', insCode, resolution],
    queryFn: () => api.candles(insCode!, resolution),
    enabled: !!insCode,
    retry: false,
    refetchInterval: 30_000,
  })

export const useUnderlyingCandles = (symbol?: string) =>
  useQuery({
    queryKey: ['underlyingCandles', symbol],
    queryFn: () => api.underlyingCandles(symbol!),
    enabled: !!symbol,
    staleTime: 10 * 60_000,
    retry: false,
  })

export const useDivergence = (insCode?: string) =>
  useQuery({
    queryKey: ['divergence', insCode],
    queryFn: () => api.divergence(insCode!),
    enabled: !!insCode,
    retry: false,
  })

export const useLiveQuote = (insCode?: string) =>
  useQuery({
    queryKey: ['liveQuote', insCode],
    queryFn: () => api.liveQuote(insCode!),
    enabled: !!insCode,
    retry: false,
    refetchInterval: 60_000,
  })

export const useLiveChain = (symbol?: string) =>
  useQuery({
    queryKey: ['liveChain', symbol],
    queryFn: () => api.liveChain(symbol!),
    enabled: !!symbol,
    retry: false,
  })

export const usePricing = (insCode?: string) =>
  useQuery({
    queryKey: ['pricing', insCode],
    queryFn: () => api.pricing(insCode!),
    enabled: !!insCode,
    retry: false,
  })

export const useChainPricing = (symbol?: string) =>
  useQuery({
    queryKey: ['chainPricing', symbol],
    queryFn: () => api.chainPricing(symbol!),
    enabled: !!symbol,
    retry: false,
  })

export const usePortfolio = (days = 30) => {
  const { user } = useAuth()
  return useQuery({
    queryKey: ['portfolio', days],
    queryFn: () => api.portfolio(days),
    enabled: !!user,
    retry: false,
    staleTime: 15_000,
    refetchInterval: 30_000,
    refetchIntervalInBackground: true,
  })
}

export const useAddPosition = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.addPosition,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['portfolio'] }),
  })
}

export const useDeletePosition = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: api.deletePosition,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['portfolio'] }),
  })
}

export const useUpdatePositionWeight = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, targetWeight }: { id: number; targetWeight: number }) => api.updatePositionWeight(id, targetWeight),
    onMutate: async ({ id, targetWeight }) => {
      await qc.cancelQueries({ queryKey: ['portfolio'] })
      const previous = qc.getQueriesData<PortfolioResponse>({ queryKey: ['portfolio'] })
      qc.setQueriesData<PortfolioResponse>({ queryKey: ['portfolio'] }, (current) => current ? {
        ...current,
        positions: current.positions.map((position) => position.id === id ? { ...position, target_weight: targetWeight } : position),
      } : current)
      return { previous }
    },
    onError: (_error, _variables, context) => {
      context?.previous.forEach(([key, value]) => qc.setQueryData(key, value))
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ['portfolio'] }),
  })
}
