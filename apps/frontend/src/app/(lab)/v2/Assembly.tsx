"use client";

import ScrollAssembly from "@/components/lab/ScrollAssembly";

const WORDS = [
  { word: "Lines.", note: "The plan arrives flat: walls as strokes, doors as arcs." },
  { word: "Walls.", note: "AXON raises what the drawing describes, in place and to scale." },
  { word: "Rooms.", note: "Furnished, lit and ready for a buyer who never reads plans." },
];

export default function Assembly() {
  return (
    <ScrollAssembly
      label="A floor plan assembling into a furnished 3D apartment as you scroll"
      className="v2-assembly"
      pinClassName="v2-assembly-pin"
      stageClassName="v2-assembly-stage"
      fill={0.84}
    >
      {(step) => (
        <>
          <div className="v2-plate" aria-hidden="true" data-rules data-in="true">
            <span className="v2-corner v2-corner-tl">Plate II</span>
            <span className="v2-corner v2-corner-tr">Assembly</span>
            <span className="v2-corner v2-corner-bl">Sample unit</span>
            <span className="v2-corner v2-corner-br">
              Frame <span data-frame>001</span> of 078
            </span>
            <i className="v2-rule v2-rule-h v2-plate-top" />
            <i className="v2-rule v2-rule-h v2-plate-bottom" />
            <i className="v2-rule v2-rule-v v2-plate-left" />
          </div>
          <div className="v2-steps" aria-live="polite">
            {WORDS.map((w, i) => (
              <div key={w.word} className="v2-step" data-on={i === step}>
                <p className="v2-step-word">{w.word}</p>
                <p className="v2-step-note">
                  <span className="v2-square" aria-hidden="true" />
                  {w.note}
                </p>
              </div>
            ))}
          </div>
        </>
      )}
    </ScrollAssembly>
  );
}
