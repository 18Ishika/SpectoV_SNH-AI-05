const base = { width: 16, height: 16, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2.2, strokeLinecap: 'round', strokeLinejoin: 'round' }

export const Check = (p) => (
  <svg {...base} {...p}><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
)
export const Cross = (p) => (
  <svg {...base} {...p}><path d="M6 6l12 12M18 6L6 18" /></svg>
)
export const Alert = (p) => (
  <svg {...base} {...p}><path d="M12 4l9 16H3L12 4z" /><path d="M12 10v4M12 17.2v.1" /></svg>
)
export const Upload = (p) => (
  <svg {...base} {...p}><path d="M12 16V4M7 9l5-5 5 5" /><path d="M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3" /></svg>
)
export const FileIcon = (p) => (
  <svg {...base} {...p}><path d="M14 3H7a1 1 0 00-1 1v16a1 1 0 001 1h10a1 1 0 001-1V7l-4-4z" /><path d="M14 3v4h4" /></svg>
)
export const Plus = (p) => (
  <svg {...base} {...p}><path d="M12 5v14M5 12h14" /></svg>
)

/* Handshake: gold cuff + hand, cream cuff + hand, curled fingers. Flat colour, no gradients. */
export const Logo = ({ size = 38 }) => {
  const BG = '#0B0B0C'
  const GOLD = '#C8A96A'
  const CREAM = '#F4EFE6'
  const finger = (d, color) => (
    <>
      <path d={d} stroke={BG} strokeWidth="7" fill="none" />
      <path d={d} stroke={color} strokeWidth="4.2" fill="none" />
    </>
  )
  return (
    <svg width={size} height={size} viewBox="4 10 56 42" fill="none" strokeLinejoin="round" strokeLinecap="round">
      <path d="M17.6 15.2 L23 19 L14.4 32.4 L9 28.4 Z" fill={GOLD} />
      <path d="M46.8 15.2 L41.6 19 L50 32.6 L55.2 28.4 Z" fill={CREAM} />
      <path d="M23 21.5 Q29 18 36 19.5 L45 34 L38 45 L27 42 L17.5 32 Z" fill={GOLD} stroke={BG} strokeWidth="1.6" />
      {finger('M38 33 L47 40', GOLD)}
      {finger('M35 38 L44 45', GOLD)}
      {finger('M32 42.5 L39 48.5', GOLD)}
      <path d="M36 19.6 C39 19 41 19.4 41.8 20.2 L49.8 33.2 L46.2 36.4 L37 29.6 L27 31 C24.2 31.4 23 28.4 25 26.6 Z" fill={CREAM} stroke={BG} strokeWidth="1.6" />
      {finger('M17.5 36 L20 38.5', CREAM)}
      {finger('M21.2 40 L23.7 42.5', CREAM)}
      {finger('M25.2 43.8 L27.6 46.2', CREAM)}
    </svg>
  )
}