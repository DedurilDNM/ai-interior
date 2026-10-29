/* Материалы, нарисованные кодом: дубовая доска и бетон.
   Оба — статичные SVG-фильтры, рисуются один раз и растягиваются на блок. */

export function OakField({ className = "", planks = 7 }: { className?: string; planks?: number }) {
  const step = 100 / planks;
  return (
    <svg className={`v4-field ${className}`} viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        {/* волокно идёт вдоль доски: частый шум поперёк, редкий вдоль,
            а прозрачность берётся из самого шума — иначе выйдет плоская заливка */}
        <filter id="v4-oak" x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.01 0.62" numOctaves="4" seed="9" result="n" />
          <feColorMatrix
            in="n"
            type="matrix"
            values="0 0 0 0 0.33  0 0 0 0 0.22  0 0 0 0 0.12  0.75 0.45 0 0 -0.2"
          />
        </filter>
      </defs>
      <rect width="100" height="100" fill="#a8896a" />
      <rect width="100" height="100" filter="url(#v4-oak)" opacity="0.85" />
      <g stroke="rgba(76,58,40,0.35)" strokeWidth="0.25">
        {Array.from({ length: planks - 1 }, (_, i) => (
          <line key={i} x1="0" x2="100" y1={(i + 1) * step} y2={(i + 1) * step} />
        ))}
      </g>
    </svg>
  );
}

export function ConcreteField({ className = "", tone = "light" }: { className?: string; tone?: "light" | "dark" }) {
  const base = tone === "dark" ? "#6b6560" : "#cfcac2";
  // тёмные крапины бетона: цвет постоянный, прозрачность — из шума
  const grain =
    tone === "dark"
      ? "0 0 0 0 0.22  0 0 0 0 0.21  0 0 0 0 0.19  0.5 0.4 0 0 -0.18"
      : "0 0 0 0 0.45  0 0 0 0 0.43  0 0 0 0 0.39  0.5 0.4 0 0 -0.2";
  return (
    <svg className={`v4-field ${className}`} viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <filter id={`v4-concrete-${tone}`} x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="4" seed="4" result="n" />
          <feColorMatrix in="n" type="matrix" values={grain} />
        </filter>
      </defs>
      <rect width="100" height="100" fill={base} />
      <rect width="100" height="100" filter={`url(#v4-concrete-${tone})`} opacity="0.5" />
      {/* следы опалубки */}
      <g fill="rgba(90,84,76,0.22)">
        <circle cx="16" cy="22" r="0.5" />
        <circle cx="48" cy="22" r="0.5" />
        <circle cx="80" cy="22" r="0.5" />
        <circle cx="16" cy="70" r="0.5" />
        <circle cx="48" cy="70" r="0.5" />
        <circle cx="80" cy="70" r="0.5" />
      </g>
      <g stroke="rgba(90,84,76,0.16)" strokeWidth="0.2">
        <line x1="0" x2="100" y1="46" y2="46" />
        <line x1="32" x2="32" y1="0" y2="100" />
        <line x1="66" x2="66" y1="0" y2="100" />
      </g>
    </svg>
  );
}

/** Чёрный блок-логотип: прямоугольник и подпись под ним. */
export function BlockLogo({ href = "/v4" }: { href?: string }) {
  return (
    <a className="v4-logo" href={href}>
      <span className="v4-logo-block" aria-hidden="true" />
      <span className="v4-logo-word">
        axon
        <br />
        plan to interior
      </span>
    </a>
  );
}
