import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'

export const useInstruments = () =>
  useQuery({ queryKey: ['instruments'], queryFn: api.instruments, staleTime: 5 * 60_000 })

export const useTickDates = (insCode?: string) =>
  useQuery({
    queryKey: ['tickDates', insCode],
    queryFn: () => api.tickDates(insCode!),
    enabled: !!insCode,
  })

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
  })

export const useDivergence = (insCode?: string) =>
  useQuery({
    queryKey: ['divergence', insCode],
    queryFn: () => api.divergence(insCode!),
    enabled: !!insCode,
    retry: false,
  })
