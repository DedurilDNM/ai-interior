"use client";

import { useEffect, useState } from "react";

const ITEMS = [
  { id: "v4-tour", label: "Tour" },
  { id: "v4-finishes", label: "Finishes" },
  { id: "v4-process", label: "Process" },
  { id: "v4-buyers", label: "For buyers" },
];

/** Меню ровными колонками: активный пункт залит чёрным и следует за прокруткой. */
export default function Nav({ signIn }: { signIn: { label: string; href: string } }) {
  const [active, setActive] = useState(ITEMS[0].id);

  useEffect(() => {
    const sections = ITEMS.map((i) => document.getElementById(i.id)).filter(Boolean) as HTMLElement[];
    if (!sections.length) return;
    const io = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible) setActive(visible.target.id);
      },
      { rootMargin: "-45% 0px -45% 0px", threshold: [0, 0.2, 0.6] },
    );
    sections.forEach((s) => io.observe(s));
    return () => io.disconnect();
  }, []);

  return (
    <nav className="v4-nav" aria-label="Sections">
      {ITEMS.map((i) => (
        <a key={i.id} href={`#${i.id}`} aria-current={active === i.id ? "true" : undefined}>
          {i.label}
        </a>
      ))}
      <a href={signIn.href}>{signIn.label}</a>
    </nav>
  );
}
