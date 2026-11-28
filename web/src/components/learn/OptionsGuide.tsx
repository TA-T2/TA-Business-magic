import { useState } from 'react'
import { faNum } from '../../lib/format'

export function OptionsGuide({ onExplore }: { onExplore: () => void }) {
  const [spot,setSpot]=useState(1100); const strike=1000; const premium=80
  const call=Math.max(spot-strike,0)-premium; const put=Math.max(strike-spot,0)-premium
  const state=spot>strike?'ITM':spot===strike?'ATM':'OTM'
  return <div className="learn-page h-full overflow-y-auto p-4 sm:p-7">
    <section className="learn-hero"><span className="kicker">راهنمای سریع اختیار</span><h1>اختیار را با شکل و عدد یاد بگیرید، نه با تعریف‌های سنگین</h1><p>از حق خرید و فروش شروع کنید؛ بعد سراغ قیمت اعمال، پریمیوم و ارزش قرارداد بروید.</p><button onClick={onExplore}>دیدن قراردادهای واقعی بازار</button></section>
    <section className="concept-pair"><Concept kind="call" title="اختیار خرید (Call)" text="حق خرید دارایی در قیمت اعمال است. خریدار از رشد قیمت سود می‌برد و زیانش به پریمیوم محدود می‌شود."/><Concept kind="put" title="اختیار فروش (Put)" text="حق فروش دارایی در قیمت اعمال است. خریدار از افت قیمت سود می‌برد و برای پوشش ریسک هم کاربرد دارد."/></section>
    <section className="learn-simulator"><div><span className="kicker">مثال زنده</span><h2>اگر قیمت سهم تغییر کند چه می‌شود؟</h2><p>قیمت اعمال {faNum(strike)} و پریمیوم {faNum(premium)} ریال در نظر گرفته شده است.</p><label>قیمت سهم در سررسید <b>{faNum(spot)} ریال</b><input type="range" min="600" max="1400" step="20" value={spot} onChange={e=>setSpot(+e.target.value)}/></label></div><div className="sim-results"><Result title="خرید Call" value={call}/><Result title="خرید Put" value={put}/><Result title="وضعیت Call" text={state}/></div></section>
    <section className="terms-grid"><Term term="Strike" fa="قیمت اعمال" text="قیمتی که حق خرید یا فروش با آن تعریف شده است."/><Term term="Premium" fa="پریمیوم" text="هزینه‌ای که خریدار برای به‌دست‌آوردن این حق می‌پردازد."/><Term term="Expiry" fa="سررسید" text="آخرین روز اعتبار قرارداد اختیار است."/><Term term="ITM" fa="داخل سود" text="اعمال قرارداد در همین لحظه ارزش ذاتی دارد."/><Term term="ATM" fa="روی قیمت" text="قیمت دارایی و قیمت اعمال تقریباً برابرند."/><Term term="OTM" fa="خارج از سود" text="قرارداد هنوز ارزش ذاتی ندارد و ارزش زمانی مهم‌تر است."/></section>
    <section className="tick-story"><div className="tick-wave" aria-hidden="true">{[25,48,34,70,44,82,58,90,62,76,50,68].map((h,i)=><i key={i} style={{height:`${h}%`}}/>)}</div><div><span className="kicker">چرا داده تیک مهم است؟</span><h2>کندل نتیجه است؛ تیک‌ها مسیر رسیدن به آن را نشان می‌دهند</h2><p>با داده ریزمعامله می‌شود زمان، قیمت و حجم هر معامله را دید، کیفیت کندل را سنجید و رفتار نقدشوندگی قرارداد را دقیق‌تر بررسی کرد.</p></div></section>
  </div>
}
function Concept({kind,title,text}:{kind:string;title:string;text:string}){return <article className={kind}><span>{kind==='call'?'C':'P'}</span><div><h2>{title}</h2><p>{text}</p></div></article>}
function Term({term,fa,text}:{term:string;fa:string;text:string}){return <article><b dir="ltr">{term}</b><strong>{fa}</strong><p>{text}</p></article>}
function Result({title,value,text}:{title:string;value?:number;text?:string}){return <article><span>{title}</span><b style={{color:value!=null?(value>=0?'var(--pos)':'var(--neg)'):'var(--accent-2)'}}>{text ?? `${value!>=0?'+':''}${faNum(value!)} ریال`}</b></article>}
