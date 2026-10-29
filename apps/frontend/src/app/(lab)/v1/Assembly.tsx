"use client";

import ScrollAssembly from "@/components/lab/ScrollAssembly";

import { Stamp, Tab, TornSheet } from "./parts";

const NOTES = ["A flat plan comes in.", "Walls, doors and windows find their places.", "An apartment comes out. Furnished."];

export default function Assembly() {
  return (
    <ScrollAssembly
      label="A floor plan assembling into a furnished 3D apartment as you scroll"
      className="v1-assembly"
      pinClassName="v1-assembly-pin"
      stageClassName="v1-assembly-stage"
      fill={0.86}
    >
      {(step) => (
        <>
          <div className="v1-exhibit" aria-hidden="true">
            <Tab className="v1-tab-cobalt v1-exhibit-tab">Exhibit A</Tab>
            <span className="v1-exhibit-label">The sample unit, in 78 frames</span>
          </div>
          <div className="v1-notes" aria-live="polite">
            {NOTES.map((note, i) => (
              <div key={note} className="v1-note" data-on={i === step}>
                <TornSheet w={360} h={96} seed={40 + i} className="v1-note-paper" />
                <p>
                  <span className="v1-note-n">
                    {String(i + 1).padStart(2, "0")} / 03
                  </span>
                  {note}
                </p>
              </div>
            ))}
          </div>
          <div className="v1-built" data-on={step === 2} aria-hidden="true">
            <Stamp id="v1-built" ring="FILED IN 3D • READY TO SEND • FILED IN 3D • " center="BUILT" className="v1-stamp-red" />
          </div>
        </>
      )}
    </ScrollAssembly>
  );
}
