// Banderas dibujadas en SVG: Windows no muestra los emojis de banderas
// (enseña "GB", "ES"...), así que las pintamos nosotros. Simplificadas a propósito.

const FLAGS: Record<string, React.ReactNode> = {
  en: (
    <>
      <rect width="60" height="40" fill="#1d3f8f" />
      <path d="M0 0 L60 40 M60 0 L0 40" stroke="#fff" strokeWidth="8" />
      <path d="M0 0 L60 40 M60 0 L0 40" stroke="#d62839" strokeWidth="3" />
      <path d="M30 0 V40 M0 20 H60" stroke="#fff" strokeWidth="12" />
      <path d="M30 0 V40 M0 20 H60" stroke="#d62839" strokeWidth="7" />
    </>
  ),
  es: (
    <>
      <rect width="60" height="40" fill="#c8102e" />
      <rect y="10" width="60" height="20" fill="#ffc400" />
    </>
  ),
  fr: (
    <>
      <rect width="20" height="40" fill="#1f4fbf" />
      <rect x="20" width="20" height="40" fill="#fff" />
      <rect x="40" width="20" height="40" fill="#e1243b" />
    </>
  ),
  de: (
    <>
      <rect width="60" height="14" fill="#1a1a1a" />
      <rect y="13" width="60" height="14" fill="#dd2a2a" />
      <rect y="26" width="60" height="14" fill="#ffcc00" />
    </>
  ),
  it: (
    <>
      <rect width="20" height="40" fill="#1a9e4f" />
      <rect x="20" width="20" height="40" fill="#fff" />
      <rect x="40" width="20" height="40" fill="#d62839" />
    </>
  ),
  pt: (
    <>
      <rect width="24" height="40" fill="#1a7a3a" />
      <rect x="24" width="36" height="40" fill="#e12b2b" />
      <circle cx="24" cy="20" r="8" fill="#ffd23f" stroke="#c99700" strokeWidth="2" />
    </>
  ),
  zh: (
    <>
      <rect width="60" height="40" fill="#de2910" />
      <path d="M12 6 l2.4 7.2 h7.6 l-6.1 4.5 l2.3 7.3 l-6.2 -4.5 l-6.2 4.5 l2.3 -7.3 l-6.1 -4.5 h7.6z" fill="#ffde00" />
      {[
        [26, 5],
        [30, 10],
        [30, 17],
        [26, 22],
      ].map(([cx, cy]) => (
        <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r="1.8" fill="#ffde00" />
      ))}
    </>
  ),
  ca: (
    <>
      <rect width="60" height="40" fill="#fcdd09" />
      {[4.4, 13.3, 22.2, 31.1].map((y) => (
        <rect key={y} y={y} width="60" height="4.45" fill="#da121a" />
      ))}
    </>
  ),
};

export function Flag({ code, className = "h-6 w-9" }: { code: string; className?: string }) {
  return (
    <svg
      viewBox="0 0 60 40"
      className={`inline-block shrink-0 overflow-hidden rounded-md align-middle shadow-[0_2px_0_rgb(0_0_0/0.15)] ${className}`}
      role="img"
      aria-label={code}
    >
      {FLAGS[code] ?? <rect width="60" height="40" fill="#c4b0ff" />}
    </svg>
  );
}
