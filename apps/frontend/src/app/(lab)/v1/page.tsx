import type { Metadata } from "next";

import { CTA, SIGN_IN, finishSrc } from "@/components/lab/content";
import PlanDrawing from "@/components/lab/PlanDrawing";

import Assembly from "./Assembly";
import FinishWall from "./FinishWall";
import { anton, courier, garamond } from "./fonts";
import { GrainDefs, Paperclip, PhoneLink, Stamp, Tab, Tape, TornSheet } from "./parts";
import "./v1.css";

export const metadata: Metadata = {
  title: "AXON — Case File",
  description: "AXON turns the floor plan you already have into a 3D apartment your buyer can walk through.",
};

const CONTENTS = [
  "A 3D tour that opens from a link",
  "Orbit, top-down and a first-person walk",
  "Three finishes on one layout",
  "Works on a phone, nothing to install",
];

function Cta() {
  return (
    <div className="v1-cta">
      <Tab as="a" href={CTA.href} className="v1-tab-yellow v1-cta-tab">
        {CTA.label}
      </Tab>
      <p className="v1-cta-note">PDF, JPG or PNG. Your first plan is free.</p>
    </div>
  );
}

function Collage() {
  return (
    <div className="v1-collage" role="img" aria-label="A torn sheet with the floor plan, a polaroid of the finished apartment and a red received stamp">
      <TornSheet w={420} h={420} seed={11} className="v1-collage-sheet">
        <g transform="translate(34 34) scale(0.88)" className="v1-ink-plan">
          <PlanDrawing furniture={false} title="" />
        </g>
      </TornSheet>
      <Tape className="v1-collage-tape" seed={5} />
      <div className="v1-collage-polaroid">
        <Paperclip className="v1-collage-clip" />
        <span className="v1-polaroid-photo">
          <img src={finishSrc("scandi")} alt="" />
        </span>
        <span className="v1-polaroid-caption">Sample unit, Scandinavian</span>
      </div>
      <div className="v1-collage-slip">
        <TornSheet w={250} h={104} seed={23} className="v1-slip-paper" />
        <pre>{"walls ........ found\ndoors ........ found\nwindows ...... found"}</pre>
      </div>
      <Stamp id="v1-received" ring="PLAN RECEIVED • BUILT IN 3D • PLAN RECEIVED • " center="AXON" sub="FILED" className="v1-stamp-red v1-collage-stamp" />
    </div>
  );
}

export default function CaseFilePage() {
  return (
    <div className={`v1 ${anton.variable} ${garamond.variable} ${courier.variable}`}>
      <GrainDefs />
      <header className="v1-header">
        <a href="#method" className="v1-header-link">
          How it works
        </a>
        <a href="/v1" className="v1-logo">
          AXON
        </a>
        <a href={SIGN_IN.href} className="v1-header-link v1-header-end">
          {SIGN_IN.label}
        </a>
      </header>

      <main>
        <section className="v1-hero">
          <h1 className="v1-hero-title">Nobody buys a floor plan</h1>
          <div className="v1-hero-split">
            <div className="v1-hero-copy">
              <p className="v1-hero-sub">
                Your buyer can’t read a drawing. AXON turns the plan you already have into an apartment they can walk
                through, and you send it as a link.
              </p>
              <Cta />
            </div>
            <Collage />
          </div>
        </section>

        <Assembly />

        <div className="v1-stack">
          <section className="v1-folder v1-folder-cobalt" style={{ ["--i" as string]: 0 }} aria-labelledby="v1-case1">
            <div className="v1-folder-tabs">
              <Tab className="v1-tab-cobalt">Why plans don’t sell</Tab>
            </div>
            <div className="v1-folder-body">
              <span className="v1-folder-label">Case 01: the problem</span>
              <div className="v1-folder-grid">
                <div>
                  <h2 id="v1-case1" className="v1-h2">
                    A plan asks your buyer to imagine. Most won’t.
                  </h2>
                  <p className="v1-typed">
                    Lines, arcs and square metres mean something to you. To a buyer they are a puzzle. So they hesitate,
                    ask for a showroom, or buy the flat they could picture. AXON hands them the picture: the apartment
                    itself, built from the plan you already have.
                  </p>
                </div>
                <div className="v1-notebook">
                  <p className="v1-notebook-title">In every file</p>
                  <ul>
                    {CONTENTS.map((c) => (
                      <li key={c}>{c}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          </section>

          <section id="method" className="v1-folder v1-folder-red" style={{ ["--i" as string]: 1 }} aria-labelledby="v1-case2">
            <div className="v1-folder-tabs">
              <Tab className="v1-tab-red">How it works</Tab>
            </div>
            <div className="v1-folder-body">
              <span className="v1-folder-label">Case 02: the method</span>
              <h2 id="v1-case2" className="v1-h2">
                Three steps. One of them is yours.
              </h2>
              <ol className="v1-cards">
                <li className="v1-card" style={{ ["--tilt" as string]: "-1.5deg" }}>
                  <Paperclip className="v1-card-clip" />
                  <div className="v1-card-art v1-ink-plan">
                    <PlanDrawing furniture={false} title="" />
                  </div>
                  <h3>1. Upload the plan</h3>
                  <p>PDF, JPG or PNG. A sales layout or a technical drawing.</p>
                </li>
                <li className="v1-card" style={{ ["--tilt" as string]: "1.2deg" }}>
                  <Paperclip className="v1-card-clip" />
                  <div className="v1-card-art v1-ink-plan v1-ink-detect">
                    <PlanDrawing furniture={false} detect title="" />
                  </div>
                  <h3>2. Check what it found</h3>
                  <p>AXON marks walls, doors and windows. Fix a miss right on the plan. Usually a minute.</p>
                </li>
                <li className="v1-card" style={{ ["--tilt" as string]: "-0.6deg" }}>
                  <Paperclip className="v1-card-clip" />
                  <div className="v1-card-art">
                    <PhoneLink />
                  </div>
                  <h3>3. Send the link</h3>
                  <p>The tour opens on a phone or a laptop. Nothing to install.</p>
                </li>
              </ol>
            </div>
          </section>

          <section className="v1-folder v1-folder-manila" style={{ ["--i" as string]: 2 }} aria-labelledby="v1-case3">
            <div className="v1-folder-tabs">
              <Tab className="v1-tab-manila">The finishes</Tab>
            </div>
            <div className="v1-folder-body">
              <span className="v1-folder-label">Case 03: the finishes</span>
              <div className="v1-folder-grid v1-folder-grid-wide">
                <div>
                  <h2 id="v1-case3" className="v1-h2">
                    Same walls. Three lives.
                  </h2>
                  <p className="v1-typed">
                    Scandinavian, loft or minimal. Your buyer picks the one they would move into. The layout and the
                    camera stay put; only the finish changes. Pick a photo.
                  </p>
                </div>
                <FinishWall />
              </div>
            </div>
          </section>

          <section className="v1-folder v1-folder-black" style={{ ["--i" as string]: 3 }} aria-labelledby="v1-case4">
            <div className="v1-folder-tabs">
              <Tab className="v1-tab-black">Bought off-plan?</Tab>
            </div>
            <div className="v1-folder-body">
              <span className="v1-folder-label">Case 04: for buyers</span>
              <div className="v1-folder-grid">
                <div>
                  <h2 id="v1-case4" className="v1-h2">
                    See it before the keys.
                  </h2>
                  <p className="v1-serif-p">
                    Upload the plan from your contract. Walk the rooms, try a finish, see where the sofa goes — months
                    before the walls are up.
                  </p>
                </div>
                <div className="v1-buyer-slip">
                  <TornSheet w={380} h={150} seed={71} className="v1-slip-paper" />
                  <p>
                    One plan is on the house,
                    <br />
                    at full quality.
                  </p>
                </div>
              </div>
            </div>
          </section>
        </div>

        <section className="v1-close" aria-labelledby="v1-close-title">
          <h2 id="v1-close-title" className="v1-close-title">
            Send an apartment, not a PDF
          </h2>
          <p className="v1-hero-sub v1-close-sub">Upload a plan. AXON builds the rest.</p>
          <Cta />
        </section>
      </main>

      <footer className="v1-footer">
        <span>AXON, floor plans filed as apartments</span>
        <a href={SIGN_IN.href}>{SIGN_IN.label}</a>
      </footer>
    </div>
  );
}
