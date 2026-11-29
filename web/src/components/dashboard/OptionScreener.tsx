import { useEffect, useMemo, useState } from 'react'
import type { Instrument, LiveQuote, UnderlyingQuote } from '../../types'
import { faDate, faNum } from '../../lib/format'
import { ScreenerColumnsPanel, type ScreenerColumnMeta } from './ScreenerColumnsPanel'

type Row = { instrument: Instrument; quote?: LiveQuote; underlying?: UnderlyingQuote }
type CellValue = string | number | null | undefined
type Column = ScreenerColumnMeta & {
  width: number
  value: (row: Row) => CellValue
  render?: (row: Row) => React.ReactNode
}

const STORAGE_KEY = 'ekhtiar_screener_columns_v1'
const DEFAULT_ORDER = ['symbol', 'underlying', 'kind', 'lastPrice', 'dayChange', 'strike', 'expiry', 'volume', 'openInterest', 'status']
type Preferences = { order: string[]; visible: string[]; pinned: boolean }

const columns: Column[] = [
  { id:'symbol', label:'نماد', group:'مشخصات قرارداد', width:150, value:r=>r.instrument.name },
  { id:'underlying', label:'دارایی پایه', group:'مشخصات قرارداد', width:105, value:r=>r.instrument.underlying || '—' },
  { id:'kind', label:'نوع', group:'مشخصات قرارداد', width:92, value:r=>r.instrument.contract_type, render:r=><span className={r.instrument.contract_type}>{r.instrument.contract_type==='call'?'خرید':'فروش'}</span> },
  { id:'lastPrice', label:'آخرین قیمت', group:'قیمت و معامله', width:112, value:r=>r.quote?.last_price, render:r=><NumberCell value={r.quote?.last_price} /> },
  { id:'dayChange', label:'تغییر روز', group:'قیمت و معامله', width:105, value:r=>percentChange(r.quote?.last_price,r.quote?.prev_close), render:r=><PercentCell value={percentChange(r.quote?.last_price,r.quote?.prev_close)} /> },
  { id:'bid', label:'بهترین تقاضا', group:'سفارش‌ها', width:115, value:r=>r.quote?.bid_price, render:r=><NumberCell value={r.quote?.bid_price} tone="positive" /> },
  { id:'ask', label:'بهترین عرضه', group:'سفارش‌ها', width:115, value:r=>r.quote?.ask_price, render:r=><NumberCell value={r.quote?.ask_price} tone="negative" /> },
  { id:'spread', label:'فاصله خرید و فروش', group:'سفارش‌ها', width:135, value:r=>spreadPercent(r.quote), render:r=><PercentCell value={spreadPercent(r.quote)} inverse /> },
  { id:'bidVolume', label:'حجم تقاضا', group:'سفارش‌ها', width:105, value:r=>r.quote?.bid_vol, render:r=><NumberCell value={r.quote?.bid_vol} /> },
  { id:'askVolume', label:'حجم عرضه', group:'سفارش‌ها', width:105, value:r=>r.quote?.ask_vol, render:r=><NumberCell value={r.quote?.ask_vol} /> },
  { id:'volume', label:'حجم معاملات', group:'نقدشوندگی', width:115, value:r=>r.quote?.volume, render:r=><NumberCell value={r.quote?.volume} /> },
  { id:'trades', label:'تعداد معاملات', group:'نقدشوندگی', width:110, value:r=>r.quote?.trades, render:r=><NumberCell value={r.quote?.trades} /> },
  { id:'openInterest', label:'موقعیت باز', group:'نقدشوندگی', width:110, value:r=>r.quote?.open_interest, render:r=><NumberCell value={r.quote?.open_interest} /> },
  { id:'tradeValue', label:'ارزش معاملات', group:'نقدشوندگی', width:130, value:r=>(r.quote?.last_price||0)*(r.quote?.volume||0)*(r.instrument.lot_size||1), render:r=><CompactValue value={(r.quote?.last_price||0)*(r.quote?.volume||0)*(r.instrument.lot_size||1)} /> },
  { id:'underlyingPrice', label:'قیمت دارایی پایه', group:'دارایی پایه', width:135, value:r=>r.quote?.underlying_price ?? r.underlying?.last_price, render:r=><NumberCell value={r.quote?.underlying_price ?? r.underlying?.last_price} /> },
  { id:'underlyingChange', label:'تغییر دارایی پایه', group:'دارایی پایه', width:140, value:r=>percentChange(r.underlying?.last_price,r.underlying?.yesterday_price), render:r=><PercentCell value={percentChange(r.underlying?.last_price,r.underlying?.yesterday_price)} /> },
  { id:'strike', label:'قیمت اعمال', group:'ارزش‌گذاری', width:112, value:r=>r.instrument.strike, render:r=><NumberCell value={r.instrument.strike} /> },
  { id:'moneyness', label:'فاصله تا اعمال', group:'ارزش‌گذاری', width:118, value:r=>moneyness(r), render:r=><PercentCell value={moneyness(r)} /> },
  { id:'intrinsic', label:'ارزش ذاتی', group:'ارزش‌گذاری', width:112, value:r=>intrinsicValue(r), render:r=><NumberCell value={intrinsicValue(r)} /> },
  { id:'timeValue', label:'ارزش زمانی', group:'ارزش‌گذاری', width:112, value:r=>timeValue(r), render:r=><NumberCell value={timeValue(r)} /> },
  { id:'expiry', label:'سررسید', group:'زمان قرارداد', width:118, value:r=>r.instrument.expiry_date, render:r=>faDate(r.instrument.expiry_date) },
  { id:'days', label:'روز تا سررسید', group:'زمان قرارداد', width:110, value:r=>daysToExpiry(r.instrument.expiry_date), render:r=>`${faNum(daysToExpiry(r.instrument.expiry_date))} روز` },
  { id:'lotSize', label:'اندازه قرارداد', group:'مشخصات قرارداد', width:115, value:r=>r.instrument.lot_size, render:r=><NumberCell value={r.instrument.lot_size} /> },
  { id:'status', label:'وضعیت', group:'مشخصات قرارداد', width:92, value:r=>r.instrument.is_active?1:0, render:r=>r.instrument.is_active?<b className="active">فعال</b>:<b>منقضی</b> },
  { id:'insCode', label:'کد بورسی', group:'مشخصات قرارداد', width:180, value:r=>r.instrument.ins_code, render:r=><bdi className="screener-code">{r.instrument.ins_code}</bdi> },
]

interface Props {
  instruments: Instrument[]
  liveQuotes: LiveQuote[]
  underlyingQuotes: UnderlyingQuote[]
  onSelectUnderlying: (underlying: string) => void
}

export function OptionScreener({ instruments, liveQuotes, underlyingQuotes, onSelectUnderlying }: Props) {
  const initial = readPreferences()
  const [order, setOrder] = useState(initial.order)
  const [visible, setVisible] = useState(initial.visible)
  const [pinned, setPinned] = useState(initial.pinned)
  const [panelOpen, setPanelOpen] = useState(false)
  const [sort, setSort] = useState<{id:string; direction:'asc'|'desc'}>({id:'volume',direction:'desc'})

  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify({order,visible,pinned})), [order, visible, pinned])

  const quoteMap = useMemo(() => new Map(liveQuotes.map((quote) => [quote.ins_code,quote])), [liveQuotes])
  const underlyingMap = useMemo(() => new Map(underlyingQuotes.map((quote) => [normalize(quote.underlying),quote])), [underlyingQuotes])
  const rows = useMemo(() => instruments.map((instrument) => ({instrument,quote:quoteMap.get(instrument.ins_code),underlying:underlyingMap.get(normalize(instrument.underlying))})), [instruments,quoteMap,underlyingMap])
  const activeColumns = order.map((id)=>columns.find((column)=>column.id===id)).filter((column): column is Column=>!!column&&visible.includes(column.id))
  const sortedRows = useMemo(() => {
    const column = columns.find((item)=>item.id===sort.id)
    if (!column) return rows
    return [...rows].sort((a,b)=>compare(column.value(a),column.value(b))* (sort.direction==='asc'?1:-1))
  },[rows,sort])

  const toggleSort = (id:string) => setSort((current)=>current.id===id?{id,direction:current.direction==='asc'?'desc':'asc'}:{id,direction:'desc'})
  const move = (from:number,to:number) => setOrder((current)=>{
    if(from<0||to<0||from>=current.length||to>=current.length) return current
    const next=[...current]; const [item]=next.splice(from,1); next.splice(to,0,item); return next
  })
  const reset = () => { setOrder(columns.map((column)=>column.id)); setVisible(DEFAULT_ORDER); setPinned(true) }

  return <div className="glass screener-table rounded-2xl">
    <div className="screener-table-head">
      <div><b>{faNum(sortedRows.length)} قرارداد</b><span>{faNum(liveQuotes.length)} قرارداد قیمت لحظه‌ای دارند</span></div>
      <button aria-expanded={panelOpen} aria-controls="screener-columns-panel" onClick={()=>setPanelOpen(true)}><span>☷</span> تنظیم ستون‌ها <i>{faNum(activeColumns.length)}</i></button>
    </div>
    <div className="screener-scroll">
      <table style={{minWidth:activeColumns.reduce((sum,column)=>sum+column.width,0)}}>
        <thead><tr>{activeColumns.map((column)=><th key={column.id} style={{minWidth:column.width}} className={pinned&&column.id==='symbol'?'screener-pinned':''}><button onClick={()=>toggleSort(column.id)}>{column.label}<span>{sort.id===column.id?(sort.direction==='asc'?'↑':'↓'):'↕'}</span></button></th>)}</tr></thead>
        <tbody>{sortedRows.map((row)=><tr key={row.instrument.ins_code} onClick={()=>onSelectUnderlying(row.instrument.underlying)}>{activeColumns.map((column)=><td key={column.id} className={pinned&&column.id==='symbol'?'screener-pinned':''}>{column.render?column.render(row):String(column.value(row)??'—')}</td>)}</tr>)}</tbody>
      </table>
    </div>
    <footer>برای مرتب‌کردن جدول روی عنوان هر ستون بزنید. خط تیره یعنی قیمت لحظه‌ای برای آن قرارداد نرسیده است.</footer>
    <ScreenerColumnsPanel open={panelOpen} columns={columns} order={order} visible={visible} pinned={pinned} onClose={()=>setPanelOpen(false)} onToggle={(id)=>setVisible((current)=>current.includes(id)?current.filter((item)=>item!==id):[...current,id])} onMove={move} onPinnedChange={setPinned} onReset={reset} />
  </div>
}

function NumberCell({value,tone}:{value?:number|null;tone?:'positive'|'negative'}) { return <span className={tone?`number-${tone}`:''}>{value==null||!Number.isFinite(value)?'—':faNum(value)}</span> }
function PercentCell({value,inverse=false}:{value?:number|null;inverse?:boolean}) { if(value==null||!Number.isFinite(value))return <>—</>; const positive=inverse?value<=2:value>=0; return <span className={positive?'number-positive':'number-negative'}>{value>=0?'+':''}{faNum(value,1)}٪</span> }
function CompactValue({value}:{value:number}) { return <span>{value?`${faNum(value/1e9,1)} میلیارد`:'—'}</span> }
function percentChange(value?:number|null,base?:number|null){return value!=null&&base?((value/base)-1)*100:null}
function spreadPercent(quote?:LiveQuote){if(!quote?.ask_price||!quote.bid_price)return null; const mid=(quote.ask_price+quote.bid_price)/2; return mid?((quote.ask_price-quote.bid_price)/mid)*100:null}
function spot(row:Row){return row.quote?.underlying_price??row.underlying?.last_price??0}
function moneyness(row:Row){const s=spot(row); return s?((s-row.instrument.strike)/s)*100:null}
function intrinsicValue(row:Row){const s=spot(row); if(!s)return null; return Math.max(row.instrument.contract_type==='call'?s-row.instrument.strike:row.instrument.strike-s,0)}
function timeValue(row:Row){const last=row.quote?.last_price; const intrinsic=intrinsicValue(row); return last==null||intrinsic==null?null:Math.max(last-intrinsic,0)}
function daysToExpiry(value:number){if(!value)return 0; const raw=String(value); const expiry=new Date(Number(raw.slice(0,4)),Number(raw.slice(4,6))-1,Number(raw.slice(6,8))); return Math.max(0,Math.ceil((expiry.getTime()-Date.now())/86400000))}
function compare(a:CellValue,b:CellValue){if(a==null&&b==null)return 0;if(a==null)return 1;if(b==null)return -1;if(typeof a==='number'&&typeof b==='number')return a-b;return String(a).localeCompare(String(b),'fa')}
function normalize(value:string){return value.replaceAll('ي','ی').replaceAll('ك','ک').replace(/\s+/g,'').toLowerCase()}
function readPreferences():Preferences{try{const value=JSON.parse(localStorage.getItem(STORAGE_KEY)||'null') as Partial<Preferences>|null;if(Array.isArray(value?.order)&&Array.isArray(value?.visible))return {order:[...value.order,...columns.map(c=>c.id).filter(id=>!value.order!.includes(id))],visible:value.visible,pinned:value.pinned!==false}}catch{/* use defaults */}return {order:columns.map((column)=>column.id),visible:DEFAULT_ORDER,pinned:true}}
