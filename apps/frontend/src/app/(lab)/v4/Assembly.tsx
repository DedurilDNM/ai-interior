"use client";

import ScrollAssembly from "@/components/lab/ScrollAssembly";

import { ConcreteField } from "./parts";

const NOTES = [
  "the plan arrives flat",
  "walls, doors and windows take their places",
  "the apartment is furnished and ready to send",
];

export default function Assembly() {
  return (
    <ScrollAssembly
      label="A floor plan assembling into a furnished 3D apartment as you scroll"
      className="v4-assembly"
      pinClassName="v4-assembly-pin"
      stageClassName="v4-assembly-stage"
      fill={0.82}
    >
      {(step) => (
        <>
          <ConcreteField className="v4-assembly-field" />
          <div className="v4-assembly-head">
            <span>assembly</span>
            <span>
              frame <span data-frame>001</span> / 078
            </span>
          </div>
          <div className="v4-progress" aria-hidden="true">
            <i />
          </div>
          <p className="v4-assembly-note" aria-live="polite">
            <span className="v4-note-n">{String(step + 1).padStart(2, "0")}</span>
            {NOTES[step]}
          </p>
        </>
      )}
    </ScrollAssembly>
  );
}
