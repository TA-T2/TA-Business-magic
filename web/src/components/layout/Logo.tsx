export function LogoMark({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 26 26" fill="none" xmlns="http://www.w3.org/2000/svg">
      <polygon
        points="13,2 24,13 13,24 2,13"
        stroke="var(--accent)"
        strokeWidth="1.5"
        fill="var(--accent-soft)"
      />
      <line x1="13" y1="0" x2="13" y2="26" stroke="var(--accent)" strokeWidth="1" opacity="0.35" />
      <line x1="0" y1="13" x2="26" y2="13" stroke="var(--accent)" strokeWidth="1" opacity="0.2" />
      <circle cx="13" cy="13" r="2" fill="var(--accent)" />
    </svg>
  )
}
