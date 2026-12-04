// The PalGIS mark: a folded map with a location pin, on the brand blue.
// The same drawing is the browser tab icon (public/favicon.svg).
export default function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="8" fill="#1f5fbf" />
      <path d="M5 11 12 8.5l8 3 7-2.5v14l-7 2.5-8-3L5 25z" fill="#17417f" stroke="#85ade6"
            strokeWidth="1.3" strokeLinejoin="round" />
      <path d="M12 8.5v14M20 11.5v14" stroke="#85ade6" strokeWidth="1.3" />
      <path d="M16 6a5.2 5.2 0 0 0-5.2 5.2c0 3.8 5.2 9.3 5.2 9.3s5.2-5.5 5.2-9.3A5.2 5.2 0 0 0 16 6z" fill="#fff" />
      <circle cx="16" cy="11.2" r="2" fill="#1f5fbf" />
    </svg>
  )
}
