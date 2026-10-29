"use client";

import { useEffect, useRef, useState } from "react";

/** Перекрестье и живые координаты курсора, как в CAD.
 *  На тач-устройствах и при reduce motion остаётся статичная отметка. */
export default function Coords() {
  const [xy, setXy] = useState<[number, number] | null>(null);
  const frame = useRef(0);

  useEffect(() => {
    const host = document.querySelector<HTMLElement>(".v5-hero");
    if (!host || window.matchMedia("(pointer: coarse)").matches) return;
    let last: [number, number] = [0, 0];
    const onMove = (e: PointerEvent) => {
      const r = host.getBoundingClientRect();
      last = [Math.round(e.clientX - r.left), Math.round(e.clientY - r.top)];
      host.style.setProperty("--cx", `${last[0]}px`);
      host.style.setProperty("--cy", `${last[1]}px`);
      if (!frame.current) {
        frame.current = requestAnimationFrame(() => {
          frame.current = 0;
          setXy(last);
        });
      }
    };
    const onLeave = () => setXy(null);
    host.addEventListener("pointermove", onMove);
    host.addEventListener("pointerleave", onLeave);
    return () => {
      cancelAnimationFrame(frame.current);
      host.removeEventListener("pointermove", onMove);
      host.removeEventListener("pointerleave", onLeave);
    };
  }, []);

  return (
    <>
      <div className="v5-crosshair" data-on={xy ? "true" : "false"} aria-hidden="true">
        <i className="v5-crosshair-x" />
        <i className="v5-crosshair-y" />
      </div>
      <p className="v5-readout" aria-hidden="true">
        [{xy ? `${xy[0]},${xy[1]}` : "0,0"}]
      </p>
    </>
  );
}
