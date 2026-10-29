"use client";

import { useEffect } from "react";

/** Отмечает разделы с волосяными линиями, когда они входят в экран:
 *  линии прорисовываются один раз. Без JS линии просто видны. */
export default function Reveal() {
  useEffect(() => {
    const root = document.querySelector<HTMLElement>(".v2");
    if (!root || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const targets = root.querySelectorAll<HTMLElement>("[data-rules]");
    root.dataset.motion = "on";
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            (e.target as HTMLElement).dataset.in = "true";
            io.unobserve(e.target);
          }
        }
      },
      { threshold: 0.18 },
    );
    targets.forEach((t) => io.observe(t));
    return () => io.disconnect();
  }, []);
  return null;
}
