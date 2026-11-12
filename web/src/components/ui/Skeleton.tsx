export function Skeleton({ className = '' }: { className?: string }) {
  return (
    <div
      className={`animate-pulse rounded-md bg-[var(--surface-3)] ${className}`}
      style={{ backgroundImage: 'linear-gradient(90deg, var(--surface-3), var(--surface-2), var(--surface-3))', backgroundSize: '200% 100%' }}
    />
  )
}
