import { useMemo } from 'react'
import { useAuth } from '../../context/AuthContext'
import { usePortfolio } from '../../hooks/useApi'
import { faDate, faNum } from '../../lib/format'

export function AccountPage({ onPortfolio, onMarket }: { onPortfolio: () => void; onMarket: () => void }) {
  const { user, logout } = useAuth()
  const { data } = usePortfolio()
  const positions = data?.positions ?? []
  const profile = useMemo(() => {
    const now = Number(new Date().toISOString().slice(0, 10).replaceAll('-', ''))
    const expiring = positions.filter((p) => p.expiry_date >= now).sort((a, b) => a.expiry_date - b.expiry_date).slice(0, 4)
    const allocated = positions.reduce((sum, p) => sum + (p.target_weight || 0), 0)
    const underlyings = new Set(positions.map((p) => p.underlying).filter(Boolean)).size
    return { expiring, allocated, underlyings }
  }, [positions])

  if (!user) return <div className="flex h-full items-center justify-center text-sm text-[var(--text-3)]">برای دیدن پنل کاربری وارد حساب شوید.</div>

  return <div className="h-full overflow-y-auto px-4 py-6 sm:px-8">
    <div className="mx-auto max-w-6xl space-y-5">
      <section className="glass relative overflow-hidden rounded-3xl p-5 sm:p-7">
        <div className="absolute inset-y-0 right-0 w-1 bg-[var(--brand-gradient)]" />
        <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
          <div className="grid h-16 w-16 place-items-center rounded-2xl bg-[var(--accent-soft)] text-2xl font-black text-[var(--accent)]">{user.display_name.slice(0, 1)}</div>
          <div><span className="kicker">حساب کاربری</span><h1 className="mt-1 text-2xl font-black">{user.display_name}</h1><p className="mt-1 font-mono text-[11px] text-[var(--text-3)]" dir="ltr">{user.email}</p></div>
          <div className="sm:mr-auto"><button onClick={logout} className="rounded-xl border border-[var(--border)] px-4 py-2 text-[11px] text-[var(--text-3)] hover:border-[var(--neg)] hover:text-[var(--neg)]">خروج از حساب</button></div>
        </div>
      </section>

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Metric label="موقعیت باز" value={faNum(positions.length)} />
        <Metric label="دارایی پایه" value={faNum(profile.underlyings)} />
        <Metric label="بازده پورتفولیو" value={`${faNum(data?.summary.return_pct ?? 0, 1)}٪`} tone={(data?.summary.return_pct ?? 0) >= 0 ? 'var(--pos)' : 'var(--neg)'} />
        <Metric label="وزن هدف ثبت‌شده" value={`${faNum(profile.allocated, 0)}٪`} tone={profile.allocated === 100 ? 'var(--pos)' : 'var(--warn)'} />
      </section>

      <section className="grid gap-4 lg:grid-cols-[1.2fr_.8fr]">
        <div className="glass rounded-2xl p-5"><div className="mb-4"><span className="kicker">سررسیدهای نزدیک</span><h2 className="mt-1 text-sm font-bold">قراردادهایی که باید زیر نظر باشند</h2></div>{profile.expiring.length ? <div className="space-y-2">{profile.expiring.map((p) => <div key={p.id} className="flex items-center justify-between rounded-xl bg-[var(--surface-2)] px-4 py-3"><div><b className="text-xs">{p.name}</b><span className="mr-2 text-[9px] text-[var(--text-4)]">{p.underlying}</span></div><span className="font-mono text-[10px] text-[var(--accent-2)]">{faDate(p.expiry_date)}</span></div>)}</div> : <p className="py-8 text-center text-xs text-[var(--text-4)]">موقعیت فعالی برای پیگیری سررسید ندارید.</p>}</div>
        <div className="glass rounded-2xl p-5"><span className="kicker">ادامه کار</span><div className="mt-4 space-y-3"><Action title="مدیریت پورتفولیو" text="وزن‌ها، سود و زیان و تمرکز ریسک" onClick={onPortfolio} /><Action title="بررسی بازار" text="زنجیره‌ها و قراردادهای فعال" onClick={onMarket} /></div><p className="mt-5 rounded-xl bg-[var(--accent-2-soft)] p-3 text-[10px] leading-5 text-[var(--text-3)]">اگر مجموع وزن هدف برابر ۱۰۰٪ نباشد، برنامه تخصیص سرمایه کامل نیست.</p></div>
      </section>
    </div>
  </div>
}

function Metric({ label, value, tone }: { label: string; value: string; tone?: string }) { return <div className="glass rounded-2xl p-4"><span className="text-[10px] text-[var(--text-4)]">{label}</span><b className="mt-2 block font-mono text-xl" style={{ color: tone ?? 'var(--text-1)' }}>{value}</b></div> }
function Action({ title, text, onClick }: { title: string; text: string; onClick: () => void }) { return <button onClick={onClick} className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-4 text-right transition hover:border-[var(--accent)]"><b className="block text-xs">{title}</b><span className="mt-1 block text-[9px] text-[var(--text-4)]">{text}</span></button> }
