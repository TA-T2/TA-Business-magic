import { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, SlidersHorizontal } from 'lucide-react'
import type { Instrument, LiveQuote, UnderlyingQuote } from '../../types'
import { faDate, faDigits, faNum } from '../../lib/format'
import { ScreenerColumnsPanel, type ScreenerColumnMeta } from './ScreenerColumnsPanel'

type Metrics = { iv:number|null; delta:number|null; gamma:number|null; theta:number|null; vega:number|null; rho:number|null; leverage:number|null; breakEven:number|null; bidShare:number|null; marketStrength:number|null; ivRank:number|null; ivPercentile:number|null; wiv:number|null }
type Row = { instrument:Instrument; quote?:LiveQuote; underlying?:UnderlyingQuote; metrics:Metrics }
type CellValue = string | number | null | undefined
type Column = ScreenerColumnMeta & { width:number; value:(row:Row)=>CellValue; render?:(row:Row)=>React.ReactNode }

const STORAGE_KEY = 'ekhtiar_screener_columns_v2'
const PAGE_SIZE = 80
const DEFAULT_ORDER = ['symbol','underlying','kind','lastPrice','dayChange','bid','ask','strike','expiry','volume','openInterest','iv','delta','status']
type Preferences = { order:string[]; visible:string[]; pinned:boolean }

const columns:Column[] = [
  {id:'symbol',label:'نماد',group:'مشخصات قرارداد',width:150,value:r=>r.instrument.name},
  {id:'underlying',label:'دارایی پایه',group:'مشخصات قرارداد',width:110,value:r=>r.instrument.underlying||'—'},
  {id:'kind',label:'نوع',group:'مشخصات قرارداد',width:92,value:r=>r.instrument.contract_type,render:r=><span className={r.instrument.contract_type}>{r.instrument.contract_type==='call'?'خرید':'فروش'}</span>},
  {id:'lastPrice',label:'آخرین قیمت',group:'قیمت و معامله',width:112,value:r=>r.quote?.last_price,render:r=><NumberCell value={r.quote?.last_price}/>},
  {id:'closePrice',label:'قیمت پایانی',group:'قیمت و معامله',width:112,value:r=>r.quote?.close_price,render:r=><NumberCell value={r.quote?.close_price}/>},
  {id:'prevClose',label:'پایانی دیروز',group:'قیمت و معامله',width:112,value:r=>r.quote?.prev_close,render:r=><NumberCell value={r.quote?.prev_close}/>},
  {id:'dayChange',label:'تغییر روز',group:'قیمت و معامله',width:105,value:r=>percentChange(r.quote?.last_price,r.quote?.prev_close),render:r=><PercentCell value={percentChange(r.quote?.last_price,r.quote?.prev_close)}/>},
  {id:'bid',label:'بهترین تقاضا',group:'دفتر سفارش',width:115,value:r=>r.quote?.bid_price,render:r=><NumberCell value={r.quote?.bid_price} tone="positive"/>},
  {id:'ask',label:'بهترین عرضه',group:'دفتر سفارش',width:115,value:r=>r.quote?.ask_price,render:r=><NumberCell value={r.quote?.ask_price} tone="negative"/>},
  {id:'spread',label:'فاصله خرید و فروش',group:'دفتر سفارش',width:138,value:r=>spreadPercent(r.quote),render:r=><PercentCell value={spreadPercent(r.quote)} inverse/>},
  {id:'bidVolume',label:'حجم تقاضا',group:'دفتر سفارش',width:105,value:r=>r.quote?.bid_vol,render:r=><NumberCell value={r.quote?.bid_vol}/>},
  {id:'askVolume',label:'حجم عرضه',group:'دفتر سفارش',width:105,value:r=>r.quote?.ask_vol,render:r=><NumberCell value={r.quote?.ask_vol}/>},
  {id:'bidShare',label:'قدرت خرید',group:'دفتر سفارش',width:105,value:r=>r.metrics.bidShare,render:r=><PercentCell value={r.metrics.bidShare}/>},
  {id:'marketStrength',label:'تراز سفارش',group:'دفتر سفارش',width:105,value:r=>r.metrics.marketStrength,render:r=><PercentCell value={r.metrics.marketStrength}/>},
  {id:'volume',label:'حجم معاملات',group:'نقدشوندگی',width:115,value:r=>r.quote?.volume,render:r=><NumberCell value={r.quote?.volume}/>},
  {id:'trades',label:'تعداد معاملات',group:'نقدشوندگی',width:110,value:r=>r.quote?.trades,render:r=><NumberCell value={r.quote?.trades}/>},
  {id:'openInterest',label:'موقعیت باز',group:'نقدشوندگی',width:110,value:r=>r.quote?.open_interest,render:r=><NumberCell value={r.quote?.open_interest}/>},
  {id:'tradeValue',label:'ارزش معاملات',group:'نقدشوندگی',width:130,value:r=>(r.quote?.last_price||0)*(r.quote?.volume||0)*(r.instrument.lot_size||1),render:r=><CompactValue value={(r.quote?.last_price||0)*(r.quote?.volume||0)*(r.instrument.lot_size||1)}/>},
  {id:'underlyingPrice',label:'آخرین قیمت پایه',group:'دارایی پایه',width:135,value:r=>spot(r),render:r=><NumberCell value={spot(r)||null}/>},
  {id:'underlyingChange',label:'تغییر دارایی پایه',group:'دارایی پایه',width:140,value:r=>percentChange(r.underlying?.last_price,r.underlying?.yesterday_price),render:r=><PercentCell value={percentChange(r.underlying?.last_price,r.underlying?.yesterday_price)}/>},
  {id:'strike',label:'قیمت اعمال',group:'ارزش‌گذاری',width:112,value:r=>r.instrument.strike,render:r=><NumberCell value={r.instrument.strike}/>},
  {id:'moneyness',label:'فاصله تا اعمال',group:'ارزش‌گذاری',width:118,value:r=>moneyness(r),render:r=><PercentCell value={moneyness(r)}/>},
  {id:'intrinsic',label:'ارزش ذاتی',group:'ارزش‌گذاری',width:112,value:r=>intrinsicValue(r),render:r=><NumberCell value={intrinsicValue(r)}/>},
  {id:'timeValue',label:'ارزش زمانی',group:'ارزش‌گذاری',width:112,value:r=>timeValue(r),render:r=><NumberCell value={timeValue(r)}/>},
  {id:'breakEven',label:'نقطه سربه‌سر',group:'ارزش‌گذاری',width:118,value:r=>r.metrics.breakEven,render:r=><NumberCell value={r.metrics.breakEven}/>},
  {id:'leverage',label:'اهرم',group:'ارزش‌گذاری',width:90,value:r=>r.metrics.leverage,render:r=><DecimalCell value={r.metrics.leverage} suffix="×"/>},
  {id:'iv',label:'نوسان ضمنی',group:'نوسان و گرین‌ها',width:110,value:r=>r.metrics.iv,render:r=><PercentCell value={r.metrics.iv==null?null:r.metrics.iv*100}/>},
  {id:'wiv',label:'نوسان وزنی نماد',group:'نوسان و گرین‌ها',width:128,value:r=>r.metrics.wiv,render:r=><PercentCell value={r.metrics.wiv==null?null:r.metrics.wiv*100}/>},
  {id:'ivRank',label:'رتبه IV',group:'نوسان و گرین‌ها',width:100,value:r=>r.metrics.ivRank,render:r=><PercentCell value={r.metrics.ivRank}/>},
  {id:'ivPercentile',label:'صدک IV',group:'نوسان و گرین‌ها',width:100,value:r=>r.metrics.ivPercentile,render:r=><PercentCell value={r.metrics.ivPercentile}/>},
  {id:'delta',label:'دلتا',group:'نوسان و گرین‌ها',width:88,value:r=>r.metrics.delta,render:r=><DecimalCell value={r.metrics.delta}/>},
  {id:'gamma',label:'گاما',group:'نوسان و گرین‌ها',width:88,value:r=>r.metrics.gamma,render:r=><DecimalCell value={r.metrics.gamma} digits={5}/>},
  {id:'theta',label:'تتا',group:'نوسان و گرین‌ها',width:88,value:r=>r.metrics.theta,render:r=><DecimalCell value={r.metrics.theta}/>},
  {id:'vega',label:'وگا',group:'نوسان و گرین‌ها',width:88,value:r=>r.metrics.vega,render:r=><DecimalCell value={r.metrics.vega}/>},
  {id:'rho',label:'رو',group:'نوسان و گرین‌ها',width:88,value:r=>r.metrics.rho,render:r=><DecimalCell value={r.metrics.rho}/>},
  {id:'expiry',label:'سررسید',group:'زمان قرارداد',width:118,value:r=>r.instrument.expiry_date,render:r=>faDate(r.instrument.expiry_date)},
  {id:'days',label:'روز تا سررسید',group:'زمان قرارداد',width:110,value:r=>remainingDays(r),render:r=>`${faNum(remainingDays(r))} روز`},
  {id:'lotSize',label:'اندازه قرارداد',group:'مشخصات قرارداد',width:115,value:r=>r.instrument.lot_size,render:r=><NumberCell value={r.instrument.lot_size}/>},
  {id:'status',label:'وضعیت',group:'مشخصات قرارداد',width:92,value:r=>r.instrument.is_active?1:0,render:r=>r.instrument.is_active?<b className="active">فعال</b>:<b>منقضی</b>},
  {id:'insCode',label:'کد بورسی',group:'مشخصات قرارداد',width:180,value:r=>r.instrument.ins_code,render:r=><bdi className="screener-code">{r.instrument.ins_code}</bdi>},
]

interface Props { instruments:Instrument[]; liveQuotes:LiveQuote[]; underlyingQuotes:UnderlyingQuote[]; onSelectUnderlying:(underlying:string)=>void }

export function OptionScreener({instruments,liveQuotes,underlyingQuotes,onSelectUnderlying}:Props){
  const initial=readPreferences()
  const [order,setOrder]=useState(initial.order)
  const [visible,setVisible]=useState(initial.visible)
  const [pinned,setPinned]=useState(initial.pinned)
  const [panelOpen,setPanelOpen]=useState(false)
  const [sort,setSort]=useState<{id:string;direction:'asc'|'desc'}>({id:'volume',direction:'desc'})
  const [page,setPage]=useState(0)
  useEffect(()=>localStorage.setItem(STORAGE_KEY,JSON.stringify({order,visible,pinned})),[order,visible,pinned])
  const quoteMap=useMemo(()=>new Map(liveQuotes.map(q=>[q.ins_code,q])),[liveQuotes])
  const underlyingMap=useMemo(()=>new Map(underlyingQuotes.map(q=>[normalize(q.underlying),q])),[underlyingQuotes])
  const rows=useMemo(()=>buildRows(instruments,quoteMap,underlyingMap),[instruments,quoteMap,underlyingMap])
  const activeColumns=order.map(id=>columns.find(c=>c.id===id)).filter((c):c is Column=>!!c&&visible.includes(c.id))
  const sortedRows=useMemo(()=>{const column=columns.find(item=>item.id===sort.id);return column?[...rows].sort((a,b)=>compare(column.value(a),column.value(b))*(sort.direction==='asc'?1:-1)):rows},[rows,sort])
  const pages=Math.max(1,Math.ceil(sortedRows.length/PAGE_SIZE))
  const safePage=Math.min(page,pages-1)
  const pageRows=sortedRows.slice(safePage*PAGE_SIZE,(safePage+1)*PAGE_SIZE)
  const toggleSort=(id:string)=>{setPage(0);setSort(current=>current.id===id?{id,direction:current.direction==='asc'?'desc':'asc'}:{id,direction:'desc'})}
  const move=(from:number,to:number)=>setOrder(current=>{if(from<0||to<0||from>=current.length||to>=current.length)return current;const next=[...current];const[item]=next.splice(from,1);next.splice(to,0,item);return next})
  const reset=()=>{setOrder(columns.map(c=>c.id));setVisible(DEFAULT_ORDER);setPinned(true)}
  return <div className="glass screener-table rounded-2xl">
    <div className="screener-table-head"><div><b>{faNum(sortedRows.length)} قرارداد</b><span>{faNum(rows.filter(r=>r.quote).length)} قرارداد با قیمت زنده، نمایش {faNum(sortedRows.length?safePage*PAGE_SIZE+1:0)} تا {faNum(Math.min((safePage+1)*PAGE_SIZE,sortedRows.length))}</span></div><button aria-expanded={panelOpen} aria-controls="screener-columns-panel" onClick={()=>setPanelOpen(true)}><SlidersHorizontal size={15}/> تنظیم ستون‌ها <i>{faNum(activeColumns.length)}</i></button></div>
    <div className="screener-scroll"><table style={{minWidth:activeColumns.reduce((sum,c)=>sum+c.width,0)}}><thead><tr>{activeColumns.map(c=><th key={c.id} style={{minWidth:c.width}} className={pinned&&c.id==='symbol'?'screener-pinned':''}><button onClick={()=>toggleSort(c.id)}>{c.label}<span>{sort.id===c.id?(sort.direction==='asc'?'↑':'↓'):'↕'}</span></button></th>)}</tr></thead><tbody>{pageRows.map(row=><tr key={row.instrument.ins_code} onClick={()=>onSelectUnderlying(row.instrument.underlying)}>{activeColumns.map(c=><td key={c.id} className={pinned&&c.id==='symbol'?'screener-pinned':''}>{c.render?c.render(row):faDigits(String(c.value(row)??'—'))}</td>)}</tr>)}</tbody></table></div>
    <footer className="screener-pagination"><span>ردیف‌ها صفحه‌بندی شده‌اند تا جدول با هزاران قرارداد هم روان بماند.</span><div><button disabled={safePage===0} onClick={()=>setPage(safePage-1)} aria-label="صفحه قبلی"><ChevronRight size={14}/></button><b>صفحه {faNum(safePage+1)} از {faNum(pages)}</b><button disabled={safePage>=pages-1} onClick={()=>setPage(safePage+1)} aria-label="صفحه بعدی"><ChevronLeft size={14}/></button></div></footer>
    <ScreenerColumnsPanel open={panelOpen} columns={columns} order={order} visible={visible} pinned={pinned} onClose={()=>setPanelOpen(false)} onToggle={id=>setVisible(current=>current.includes(id)?current.filter(item=>item!==id):[...current,id])} onMove={move} onPinnedChange={setPinned} onReset={reset}/>
  </div>
}

function buildRows(instruments:Instrument[],quoteMap:Map<string,LiveQuote>,underlyingMap:Map<string,UnderlyingQuote>){
  const base:Row[]=instruments.map(instrument=>{const quote=quoteMap.get(instrument.ins_code);const underlying=underlyingMap.get(normalize(instrument.underlying));return{instrument,quote,underlying,metrics:deriveMetrics(instrument,quote,underlying)}})
  const groups=new Map<string,Row[]>()
  for(const row of base){const key=normalize(row.instrument.underlying);groups.set(key,[...(groups.get(key)||[]),row])}
  for(const group of groups.values()){const valid=group.filter(r=>r.metrics.iv!=null).sort((a,b)=>a.metrics.iv!-b.metrics.iv!);if(!valid.length)continue;const min=valid[0].metrics.iv!,max=valid.at(-1)!.metrics.iv!;const weight=valid.reduce((s,r)=>s+(r.quote?.volume||1),0);const wiv=valid.reduce((s,r)=>s+r.metrics.iv!*(r.quote?.volume||1),0)/weight;valid.forEach((r,i)=>{r.metrics.ivRank=max===min?50:(r.metrics.iv!-min)/(max-min)*100;r.metrics.ivPercentile=valid.length===1?50:i/(valid.length-1)*100});group.forEach(r=>r.metrics.wiv=wiv)}
  return base
}
function deriveMetrics(instrument:Instrument,quote?:LiveQuote,underlying?:UnderlyingQuote):Metrics{const s=quote?.underlying_price??underlying?.last_price??0;const market=quote?.last_price||quote?.close_price||0;const days=quote?.remained_days??daysToExpiry(instrument.expiry_date);const t=Math.max(days,0)/365;const isCall=instrument.contract_type==='call';const iv=solveIv(market,s,instrument.strike,t,isCall);const g=iv?greeks(s,instrument.strike,t,.3,iv,isCall):null;const total=(quote?.bid_vol||0)+(quote?.ask_vol||0);return{iv,delta:g?.delta??null,gamma:g?.gamma??null,theta:g?.theta??null,vega:g?.vega??null,rho:g?.rho??null,leverage:g&&market>0?s*Math.abs(g.delta)/market:null,breakEven:market>0?(isCall?instrument.strike+market:Math.max(0,instrument.strike-market)):null,bidShare:total?((quote?.bid_vol||0)/total)*100:null,marketStrength:total?(((quote?.bid_vol||0)-(quote?.ask_vol||0))/total)*100:null,ivRank:null,ivPercentile:null,wiv:null}}
function solveIv(market:number,s:number,k:number,t:number,isCall:boolean){if(!market||!s||!k||!t)return null;const intrinsic=Math.max(isCall?s-k:k-s,0);if(market<intrinsic*.98||market>(isCall?s:k)*1.02)return null;let lo=.01,hi=5;for(let i=0;i<55;i++){const mid=(lo+hi)/2;if(bsPrice(s,k,t,.3,mid,isCall)>market)hi=mid;else lo=mid}const iv=(lo+hi)/2;return Number.isFinite(iv)?iv:null}
function greeks(s:number,k:number,t:number,r:number,v:number,isCall:boolean){const root=Math.sqrt(t),d1=(Math.log(s/k)+(r+v*v/2)*t)/(v*root),d2=d1-v*root,pdf=Math.exp(-d1*d1/2)/Math.sqrt(2*Math.PI),disc=Math.exp(-r*t);const delta=isCall?cdf(d1):cdf(d1)-1;const theta=(-(s*pdf*v)/(2*root)-(isCall?1:-1)*r*k*disc*cdf((isCall?1:-1)*d2))/365;return{delta,gamma:pdf/(s*v*root),theta,vega:s*pdf*root/100,rho:(isCall?k*t*disc*cdf(d2):-k*t*disc*cdf(-d2))/100}}
function bsPrice(s:number,k:number,t:number,r:number,v:number,isCall:boolean){const root=Math.sqrt(t),d1=(Math.log(s/k)+(r+v*v/2)*t)/(v*root),d2=d1-v*root;return isCall?s*cdf(d1)-k*Math.exp(-r*t)*cdf(d2):k*Math.exp(-r*t)*cdf(-d2)-s*cdf(-d1)}
function cdf(x:number){const sign=x<0?-1:1,a=Math.abs(x)/Math.sqrt(2),tt=1/(1+.3275911*a),erf=1-(((((1.061405429*tt-1.453152027)*tt+1.421413741)*tt-.284496736)*tt+.254829592)*tt)*Math.exp(-a*a);return .5*(1+sign*erf)}
function NumberCell({value,tone}:{value?:number|null;tone?:'positive'|'negative'}){return <span className={tone?`number-${tone}`:''}>{value==null||!Number.isFinite(value)||value===0?'—':faNum(value)}</span>}
function DecimalCell({value,digits=2,suffix=''}:{value?:number|null;digits?:number;suffix?:string}){return <span>{value==null||!Number.isFinite(value)?'—':`${faNum(value,digits)}${suffix}`}</span>}
function PercentCell({value,inverse=false}:{value?:number|null;inverse?:boolean}){if(value==null||!Number.isFinite(value))return <>—</>;const positive=inverse?value<=2:value>=0;return <span className={positive?'number-positive':'number-negative'}>{value>=0?'+':''}{faNum(value,1)}٪</span>}
function CompactValue({value}:{value:number}){return <span>{value?`${faNum(value/1e9,1)} میلیارد`:'—'}</span>}
function percentChange(value?:number|null,base?:number|null){if(value==null||base==null||value<=0||base<=0)return null;const pct=((value/base)-1)*100;return Math.abs(pct)>500?null:pct}
function spreadPercent(q?:LiveQuote){if(!q?.ask_price||!q.bid_price)return null;const mid=(q.ask_price+q.bid_price)/2;return mid?((q.ask_price-q.bid_price)/mid)*100:null}
function spot(row:Row){return row.quote?.underlying_price??row.underlying?.last_price??0}
function moneyness(row:Row){const s=spot(row);return s?((s-row.instrument.strike)/s)*100:null}
function intrinsicValue(row:Row){const s=spot(row);if(!s)return null;return Math.max(row.instrument.contract_type==='call'?s-row.instrument.strike:row.instrument.strike-s,0)}
function timeValue(row:Row){const last=row.quote?.last_price;const intrinsic=intrinsicValue(row);return last==null||intrinsic==null?null:Math.max(last-intrinsic,0)}
function remainingDays(row:Row){return row.quote?.remained_days??daysToExpiry(row.instrument.expiry_date)}
function daysToExpiry(value:number){if(!value)return 0;const raw=String(value);const expiry=new Date(Number(raw.slice(0,4)),Number(raw.slice(4,6))-1,Number(raw.slice(6,8)));return Math.max(0,Math.ceil((expiry.getTime()-Date.now())/86400000))}
function compare(a:CellValue,b:CellValue){if(a==null&&b==null)return 0;if(a==null)return 1;if(b==null)return-1;if(typeof a==='number'&&typeof b==='number')return a-b;return String(a).localeCompare(String(b),'fa')}
function normalize(value:string){return value.replaceAll('ي','ی').replaceAll('ك','ک').replace(/\s+/g,'').toLowerCase()}
function readPreferences():Preferences{try{const value=JSON.parse(localStorage.getItem(STORAGE_KEY)||'null') as Partial<Preferences>|null;if(Array.isArray(value?.order)&&Array.isArray(value?.visible))return{order:[...value.order,...columns.map(c=>c.id).filter(id=>!value.order!.includes(id))],visible:value.visible,pinned:value.pinned!==false}}catch{/* defaults */}return{order:columns.map(c=>c.id),visible:DEFAULT_ORDER,pinned:true}}
