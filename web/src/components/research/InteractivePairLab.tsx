import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Calculator, Play, RefreshCw, SlidersHorizontal } from 'lucide-react'
import { api } from '../../api/client'
import type { ResearchAnalysisResponse, ResearchUniverseItem } from '../../types'

const fa = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 2 })
const pct = (value?: number | null) => value == null ? '—' : `${fa.format(value * 100)}٪`
const num = (value?: number | null, digits = 2) => value == null ? '—' : new Intl.NumberFormat('fa-IR', { maximumFractionDigits: digits }).format(value)
const toLatinDigits = (value: string) => value.replace(/[۰-۹]/g, digit => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(digit)))

export function InteractivePairLab() {
  const [universe, setUniverse] = useState<ResearchUniverseItem[]>([])
  const [loadingUniverse, setLoadingUniverse] = useState(true)
  const [query, setQuery] = useState('')
  const [symbolY, setSymbolY] = useState('')
  const [symbolX, setSymbolX] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [betaMode, setBetaMode] = useState<'auto' | 'manual'>('auto')
  const [manualBeta, setManualBeta] = useState('1')
  const [betaMethod, setBetaMethod] = useState<'ols' | 'tls' | 'returns_beta' | 'median'>('ols')
  const [algorithm, setAlgorithm] = useState<'static_mean_reversion' | 'rolling_beta' | 'bollinger' | 'momentum'>('static_mean_reversion')
  const [lookback, setLookback] = useState('60')
  const [entryZ, setEntryZ] = useState('2')
  const [exitZ, setExitZ] = useState('0.5')
  const [stopZ, setStopZ] = useState('4')
  const [maxHoldingDays, setMaxHoldingDays] = useState('60')
  const [horizons, setHorizons] = useState<number[]>([60, 90, 180, 365])
  const [horizonMode, setHorizonMode] = useState<'preset' | 'custom' | 'max_available'>('preset')
  const [customHorizonText, setCustomHorizonText] = useState('60, 120, 250')
  const [result, setResult] = useState<ResearchAnalysisResponse | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.researchUniverse().then((response) => {
      setUniverse(response.symbols)
      if (response.symbols.length >= 2) {
        setSymbolY(response.symbols[0].symbol)
        setSymbolX(response.symbols[1].symbol)
        setStartDate(response.symbols[0].start_date > response.symbols[1].start_date ? response.symbols[0].start_date : response.symbols[1].start_date)
        setEndDate(response.symbols[0].end_date < response.symbols[1].end_date ? response.symbols[0].end_date : response.symbols[1].end_date)
      }
    }).catch(() => setError('فهرست نمادهای پژوهشی دریافت نشد.')).finally(() => setLoadingUniverse(false))
  }, [])

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return universe.filter(item => !needle || item.symbol.toLowerCase().includes(needle)).slice(0, 80)
  }, [query, universe])
  const itemY = universe.find(item => item.symbol === symbolY)
  const itemX = universe.find(item => item.symbol === symbolX)
  const overlapStart = itemY && itemX ? (itemY.start_date > itemX.start_date ? itemY.start_date : itemX.start_date) : ''
  const overlapEnd = itemY && itemX ? (itemY.end_date < itemX.end_date ? itemY.end_date : itemX.end_date) : ''

  const run = async () => {
    setError('')
    if (!symbolY || !symbolX || symbolY === symbolX) { setError('دو نماد متفاوت انتخاب کن.'); return }
    const customHorizons = toLatinDigits(customHorizonText).split(/[,،\s]+/).map(Number).filter(day => Number.isFinite(day) && day > 0)
    const usableHorizons = (horizonMode === 'custom' ? customHorizons : horizons).filter(day => day >= Number(lookback) + 5)
    if (horizonMode === 'max_available') usableHorizons.push(Number(lookback) + 5)
    if (!usableHorizons.length) { setError('حداقل یک افق زمانی بزرگ‌تر از دوره‌ی محاسبه انتخاب کن.'); return }
    setRunning(true)
    try {
      const response = await api.analyzePair({
        symbol_y: symbolY, symbol_x: symbolX, start_date: startDate, end_date: endDate,
        beta_mode: betaMode, manual_beta: betaMode === 'manual' ? Number(manualBeta) : undefined,
        beta_method: betaMethod, horizon_mode: horizonMode, custom_horizons: customHorizons,
        algorithm, horizons: usableHorizons, lookback: Number(lookback), entry_z: Number(entryZ), exit_z: Number(exitZ),
        stop_z: Number(stopZ), max_holding_days: Number(maxHoldingDays), borrow_rate: 0.10, commission_bps: 10, slippage_bps: 15,
      })
      setResult(response)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'اجرای تحلیل ناموفق بود.')
    } finally { setRunning(false) }
  }

  return <section className="glass mt-4 rounded-2xl border p-5">
    <div className="mb-5 flex flex-col justify-between gap-3 lg:flex-row lg:items-start">
      <div><div className="flex items-center gap-2 text-[var(--accent)]"><Calculator size={18}/><span className="kicker">INTERACTIVE PAIR LAB</span></div><h2 className="mt-2 text-xl font-black">آزمایش خودت را بساز</h2><p className="mt-2 max-w-2xl text-xs leading-6 text-[var(--text-3)]">دو نماد، بازه‌ی زمانی و روش محاسبه را انتخاب کن. نتیجه‌ی رابطه، ضریب پوشش، CADF و بک‌تست همان‌جا نمایش داده می‌شود.</p></div>
      <span className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-[11px] text-[var(--text-3)]">{loadingUniverse ? 'در حال خواندن نمادها…' : `${num(universe.length, 0)} نماد قابل بررسی`}</span>
    </div>
    <div className="mb-3 max-w-md"><Field label="جست‌وجوی نماد"><input value={query} onChange={event => setQuery(event.target.value)} placeholder="مثلاً وبملت یا خودرو" /></Field></div><div className="grid gap-3 lg:grid-cols-2">
      <SymbolPicker label="نماد اول Y" value={symbolY} onChange={setSymbolY} options={filtered}/>
      <SymbolPicker label="نماد دوم X" value={symbolX} onChange={setSymbolX} options={filtered}/>
    </div>
    <div className="mt-3 flex flex-col gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-3 text-[11px] text-[var(--text-3)] sm:flex-row sm:items-center sm:justify-between"><span>بازه‌ی مشترک قابل دریافت: <b className="text-[var(--text-1)]">{overlapStart || '—'} تا {overlapEnd || '—'}</b></span><button onClick={() => { setQuery(''); if (overlapStart) setStartDate(overlapStart); if (overlapEnd) setEndDate(overlapEnd) }} className="flex items-center gap-1 text-[var(--accent)]"><RefreshCw size={13}/> استفاده از کل بازه</button></div>
    <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5"><Field label="از تاریخ"><input type="date" value={startDate} min={overlapStart} max={overlapEnd} onChange={event => setStartDate(event.target.value)} /></Field><Field label="تا تاریخ"><input type="date" value={endDate} min={overlapStart} max={overlapEnd} onChange={event => setEndDate(event.target.value)} /></Field><Field label="روش ضریب"><select value={betaMode} onChange={event => setBetaMode(event.target.value as 'auto' | 'manual')}><option value="auto">خودکار</option><option value="manual">دستی</option></select></Field><Field label="مدل ضریب"><select value={betaMethod} disabled={betaMode === 'manual'} onChange={event => setBetaMethod(event.target.value as typeof betaMethod)}><option value="ols">OLS کلاسیک</option><option value="tls">TLS متقارن</option><option value="returns_beta">بتای بازدهی</option><option value="median">میانه‌ی مقاوم</option></select></Field><Field label="الگوریتم اجرا"><select value={algorithm} onChange={event => setAlgorithm(event.target.value as typeof algorithm)}><option value="static_mean_reversion">بازگشت به میانگین</option><option value="rolling_beta">بتای متحرک</option><option value="bollinger">بولینگر باند</option><option value="momentum">مومنتوم اسپرد</option></select></Field></div>
    <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">{betaMode === 'manual' && <Field label="ضریب دستی β"><input inputMode="decimal" value={manualBeta} onChange={event => setManualBeta(event.target.value)} /></Field>}<Field label="دوره‌ی محاسبه"><input inputMode="numeric" value={lookback} onChange={event => setLookback(event.target.value)} /></Field><Field label="ورود Z"><input inputMode="decimal" value={entryZ} onChange={event => setEntryZ(event.target.value)} /></Field><Field label="خروج Z"><input inputMode="decimal" value={exitZ} onChange={event => setExitZ(event.target.value)} /></Field><Field label="حدضرر Z"><input inputMode="decimal" value={stopZ} onChange={event => setStopZ(event.target.value)} /></Field><Field label="حد نگهداری، روز"><input inputMode="numeric" value={maxHoldingDays} onChange={event => setMaxHoldingDays(event.target.value)} /></Field></div>
    <div className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-3"><div className="mb-2 text-xs font-bold">مقایسه‌ی افق‌ها</div><p className="mb-2 text-[11px] text-[var(--text-3)]">می‌توانی افق‌های آماده را بزنی، چند عدد دلخواه وارد کنی یا کل بیشترین بازه‌ی مشترک را بررسی کنی.</p><div className="mb-3 flex flex-wrap gap-2"><button onClick={() => setHorizonMode('preset')} className={`rounded-lg border px-3 py-1.5 text-[11px] ${horizonMode === 'preset' ? 'border-[var(--accent)] text-[var(--accent)]' : 'border-[var(--border)] text-[var(--text-3)]'}`}>افق‌های آماده</button><button onClick={() => setHorizonMode('custom')} className={`rounded-lg border px-3 py-1.5 text-[11px] ${horizonMode === 'custom' ? 'border-[var(--accent)] text-[var(--accent)]' : 'border-[var(--border)] text-[var(--text-3)]'}`}>ورود دستی</button><button onClick={() => setHorizonMode('max_available')} className={`rounded-lg border px-3 py-1.5 text-[11px] ${horizonMode === 'max_available' ? 'border-[var(--accent)] text-[var(--accent)]' : 'border-[var(--border)] text-[var(--text-3)]'}`}>بیشترین افق مشترک</button></div>{horizonMode === 'preset' && <div className="flex flex-wrap gap-2">{[30, 60, 90, 180, 365, 720].map(day => <button key={day} onClick={() => setHorizons(current => current.includes(day) ? current.filter(item => item !== day) : [...current, day].sort((a,b) => a-b))} className={`rounded-lg border px-3 py-1.5 text-[11px] ${horizons.includes(day) ? 'border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]' : 'border-[var(--border)] text-[var(--text-3)]'}`}>{num(day, 0)} روز</button>)}</div>}{horizonMode === 'custom' && <Field label="افق‌ها به روز، با فاصله یا کاما"><input value={customHorizonText} onChange={event => setCustomHorizonText(event.target.value)} placeholder="مثلاً ۶۰، ۷۰، ۱۲۰" /></Field>}{horizonMode === 'max_available' && <p className="text-[11px] text-[var(--accent)]">کل داده‌ی مشترک دو نماد از اولین تا آخرین روز قابل استفاده می‌شود.</p>}</div>
    <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center"><button onClick={run} disabled={running || loadingUniverse} className="flex items-center justify-center gap-2 rounded-xl bg-[var(--accent)] px-5 py-3 text-xs font-bold text-[var(--bg)] disabled:cursor-not-allowed disabled:opacity-50"><Play size={15}/>{running ? 'در حال محاسبه…' : 'اجرای تحلیل'}</button><span className="flex items-center gap-1 text-[11px] text-[var(--text-4)]"><SlidersHorizontal size={13}/> هزینه‌ی اجرا و استقراض هم در نتیجه لحاظ می‌شود.</span></div>
    {error && <div className="mt-3 rounded-xl border border-[var(--neg)]/30 bg-[var(--neg-soft)] px-3 py-2 text-xs text-[var(--neg)]">{error}</div>}
    {result && <AnalysisResult result={result}/>} 
  </section>
}

function SymbolPicker({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: ResearchUniverseItem[] }) {
  return <Field label={label}><select value={value} onChange={event => onChange(event.target.value)}><option value="">انتخاب نماد…</option>{options.map(item => <option key={item.symbol} value={item.symbol}>{item.symbol} · {num(item.observations, 0)} روز</option>)}</select></Field>
}

function Field({ label, children }: { label: string; children: ReactNode }) { return <label className="block text-xs text-[var(--text-3)]"><span className="mb-1 block">{label}</span>{children}</label> }

function AnalysisResult({ result }: { result: ResearchAnalysisResponse }) {
  const pValue = result.p_value_display ?? (result.p_value == null ? '—' : num(result.p_value, 8))
    return <div className="mt-5 border-t border-[var(--border)] pt-5"><div className="mb-4 flex flex-col justify-between gap-2 sm:flex-row sm:items-center"><div><h3 className="font-bold">نتیجه‌ی {result.symbols[0]} / {result.symbols[1]}</h3><p className="mt-1 text-[11px] text-[var(--text-3)]">{result.analysis_start} تا {result.analysis_end} · {num(result.availability.overlap_observations, 0)} روز مشترک</p></div><span className={`rounded-xl px-3 py-2 text-[11px] ${result.stationary_5pct ? 'bg-[var(--pos-soft)] text-[var(--pos)]' : 'bg-[var(--neg-soft)] text-[var(--neg)]'}`}>{result.stationary_5pct ? 'اسپرد مانا در سطح ۵٪' : 'هم‌انباشتگی تأیید نشد'}</span></div><div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8"><Metric label="β" value={num(result.beta, 4)}/><Metric label="ADF" value={num(result.adf_stat, 3)}/><Metric label="p-value" value={pValue}/><Metric label="نیمه‌عمر" value={`${num(result.half_life, 0)} روز`}/><Metric label="بازده" value={pct(result.metrics.total_return)} tone={result.metrics.total_return >= 0 ? 'pos' : 'neg'}/><Metric label="شارپ" value={num(result.metrics.sharpe, 2)}/><Metric label="افت سرمایه" value={pct(result.metrics.max_drawdown)} tone="neg"/><Metric label="معامله" value={num(result.metrics.trade_count, 0)}/></div>{result.p_value_underflow && <p className="mt-3 text-[11px] text-[var(--text-4)]">p-value دقیقاً صفر نیست؛ مقدار آن آن‌قدر کوچک است که در محاسبه‌ی شناور به صفر گرد شده و به‌صورت کران پایین نمایش داده شده است.</p>}<div className="mt-4 grid gap-2 sm:grid-cols-4 lg:grid-cols-6"><Metric label="همبستگی بازده" value={num(result.relationship.return_correlation, 2)}/><Metric label="همبستگی اخیر" value={num(result.relationship.recent_return_correlation, 2)}/><Metric label="تغییر β" value={pct(result.relationship.beta_change_pct ?? undefined)} tone={Math.abs(result.relationship.beta_change_pct ?? 0) < 0.25 ? 'pos' : 'neg'}/><Metric label="روند اسپرد اخیر" value={num(result.relationship.spread_trend_recent, 6)}/><Metric label="نوسان اخیر/کل" value={num(result.relationship.recent_volatility / Math.max(result.relationship.full_volatility, 1e-12), 2)}/><Metric label="وضعیت رابطه" value={result.relationship.stability}/></div><div className="mt-4 overflow-x-auto rounded-xl border border-[var(--border)]"><table className="min-w-[680px] w-full text-right text-[11px]"><thead className="bg-[var(--surface-2)] text-[var(--text-3)]"><tr><th className="p-3">افق</th><th className="p-3">داده‌ی مشترک</th><th className="p-3">p-value</th><th className="p-3">بازده خالص</th><th className="p-3">شارپ</th><th className="p-3">افت سرمایه</th><th className="p-3">معامله</th></tr></thead><tbody>{result.horizons.map(item => <tr key={item.days} className="border-t border-[var(--border)]"><td className="p-3 font-bold">{num(item.days, 0)} روز</td><td className="p-3">{num(item.observations, 0)}</td>{item.sufficient && item.metrics ? <><td className="p-3">{item.p_value_display ?? num(item.p_value, 5)}</td><td className={item.metrics.total_return >= 0 ? 'p-3 text-[var(--pos)]' : 'p-3 text-[var(--neg)]'}>{pct(item.metrics.total_return)}</td><td className="p-3">{num(item.metrics.sharpe, 2)}</td><td className="p-3 text-[var(--neg)]">{pct(item.metrics.max_drawdown)}</td><td className="p-3">{num(item.metrics.trade_count, 0)}</td></> : <td className="p-3 text-[var(--neg)]" colSpan={5}>داده‌ی کافی برای این افق نیست</td>}</tr>)}</tbody></table></div><div className="mt-3 grid gap-2 sm:grid-cols-3"><Metric label="کف داده‌ی لازم" value={`${num(result.quality.minimum_required, 0)} روز`}/><Metric label="پوشش هم‌زمان" value={pct(result.quality.coverage)}/><Metric label="داده‌ی کافی؟" value={result.quality.sufficient_for_analysis ? 'بله' : 'خیر'} tone={result.quality.sufficient_for_analysis ? 'pos' : 'neg'}/></div><div className="mt-4 grid gap-4 xl:grid-cols-3"><Chart title="حرکت نسبی دو نماد"><LabChart points={result.points} lines={[['y', 'Y', 'var(--accent)'], ['x', 'X', 'var(--pos)']]}/></Chart><Chart title="اسپرد و Z-Score"><LabChart points={result.points} lines={[['zscore', 'Z-Score', 'var(--accent)']]} zero/></Chart><Chart title="مسیر سرمایه"><LabChart points={result.points} lines={[['gross_equity', 'ناخالص', 'var(--pos)'], ['net_equity', 'خالص', 'var(--accent)']]}/></Chart></div></div>
}

function Metric({ label, value, tone }: { label: string; value: string; tone?: 'pos' | 'neg' }) { return <div className="rounded-xl bg-[var(--surface-2)] p-2"><div className="text-[10px] text-[var(--text-4)]">{label}</div><div className={`mt-1 font-mono text-xs font-bold ${tone === 'pos' ? 'text-[var(--pos)]' : tone === 'neg' ? 'text-[var(--neg)]' : 'text-[var(--text-1)]'}`}>{value}</div></div> }
function Chart({ title, children }: { title: string; children: ReactNode }) { return <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface-2)] p-3"><h4 className="mb-2 text-xs font-bold">{title}</h4>{children}</div> }
function LabChart({ points, lines, zero = false }: { points: ResearchAnalysisResponse['points']; lines: Array<[string, string, string]>; zero?: boolean }) { const width = 620; const height = 170; const pad = 12; const values = lines.flatMap(([key]) => points.map(point => Number(point[key as keyof typeof point])).filter(Number.isFinite)); const min = Math.min(...values, ...(zero ? [0] : [])); const max = Math.max(...values, ...(zero ? [0] : [])); const span = max - min || 1; const yAt = (value: number) => height - pad - ((value - min) / span) * (height - pad * 2); const path = (key: string) => points.map((point, index) => { const value = Number(point[key as keyof typeof point]); if (!Number.isFinite(value)) return ''; const x = pad + index / Math.max(points.length - 1, 1) * (width - pad * 2); return `${index === 0 || !Number.isFinite(Number(points[index - 1][key as keyof typeof point])) ? 'M' : 'L'}${x.toFixed(1)},${yAt(value).toFixed(1)}` }).filter(Boolean).join(' '); return <><svg viewBox={`0 0 ${width} ${height}`} className="h-36 w-full" role="img" aria-label="نمودار تحلیل جفتی"><line x1={pad} x2={width-pad} y1={height-pad} y2={height-pad} stroke="var(--border)"/>{zero && min <= 0 && max >= 0 && <line x1={pad} x2={width-pad} y1={yAt(0)} y2={yAt(0)} stroke="var(--text-4)" strokeDasharray="4 4"/>}{lines.map(([key, , color]) => <path key={key} d={path(key)} fill="none" stroke={color} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"/> )}</svg><div className="flex gap-3 text-[10px] text-[var(--text-3)]">{lines.map(([, label, color]) => <span key={label} className="flex items-center gap-1"><i className="h-2 w-2 rounded-full" style={{ background: color }}/>{label}</span>)}</div></> }
