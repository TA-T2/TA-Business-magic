import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useAuth } from '../../context/AuthContext'
import { ApiError } from '../../api/client'

export function AuthModal({ onClose }: { onClose: () => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { login, register } = useAuth()

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'login') await login(email, password)
      else await register(email, password, displayName)
      onClose()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'خطای غیرمنتظره')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      >
        <motion.form
          initial={{ opacity: 0, scale: 0.95, y: 8 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          onClick={(e) => e.stopPropagation()}
          onSubmit={submit}
          className="glass glass-top-accent w-[340px] rounded-2xl p-5"
        >
          <h2 className="heading-brand mb-1 text-lg">{mode === 'login' ? 'خوش برگشتید' : 'حساب خودتان را بسازید'}</h2>
          <p className="mb-4 text-[11px] leading-6 text-[var(--text-3)]">موقعیت‌ها، وزن هدف و سود و زیان شما فقط در حساب خودتان نگه‌داری می‌شود.</p>

          {mode === 'register' && (
            <Field label="نام نمایشی" value={displayName} onChange={setDisplayName} placeholder="مثلاً رامین" />
          )}
          <Field label="ایمیل" value={email} onChange={setEmail} type="email" placeholder="you@example.com" />
          <Field label="رمز عبور" value={password} onChange={setPassword} type="password" placeholder="حداقل ۶ کاراکتر" />

          {error && <p className="mb-3 text-[11px]" style={{ color: 'var(--neg)' }}>{error}</p>}

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg py-2.5 text-sm font-bold text-[var(--bg)] transition-opacity disabled:opacity-50"
            style={{ background: 'var(--brand-gradient)' }}
          >
            {busy ? '...' : mode === 'login' ? 'ورود' : 'ساخت حساب'}
          </button>

          <button
            type="button"
            onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
            className="mt-3 w-full text-center text-[11px] text-[var(--text-3)] transition-colors hover:text-[var(--accent)]"
          >
            {mode === 'login' ? 'حساب ندارید؟ ثبت‌نام کنید' : 'قبلاً ثبت‌نام کرده‌اید؟ وارد شوید'}
          </button>
        </motion.form>
      </motion.div>
    </AnimatePresence>
  )
}

function Field({
  label,
  value,
  onChange,
  type = 'text',
  placeholder,
}: {
  label: string
  value: string
  onChange: (v: string) => void
  type?: string
  placeholder?: string
}) {
  return (
    <label className="mb-3 block">
      <span className="mb-1 block text-[11px] text-[var(--text-3)]">{label}</span>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        required
        className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs text-[var(--text-1)] outline-none transition-colors placeholder:text-[var(--text-4)] focus:border-[var(--accent)]"
      />
    </label>
  )
}
