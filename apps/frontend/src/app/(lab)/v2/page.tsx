import type { Metadata } from "next";

import { CTA, SIGN_IN, finishSrc } from "@/components/lab/content";
import PlanDrawing from "@/components/lab/PlanDrawing";

import Assembly from "./Assembly";
import Finishes from "./Finishes";
import { bodoni, jost } from "./fonts";
import Reveal from "./Reveal";
import "./v2.css";

export const metadata: Metadata = {
  title: "AXON — Brochure",
  description: "AXON turns the floor plan you already have into a 3D apartment your buyer can walk through.",
};

const GIVES = [
  "A link, not a file",
  "Orbit and top-down views",
  "A first-person walk through every room",
  "Three finishes on one layout",
];

const STEPS = [
  { n: "I", title: "Upload the plan", text: "PDF, JPG or PNG. A developer’s sales layout or a technical drawing from the project set." },
  { n: "II", title: "Check the reading", text: "AXON marks every wall, door and window. Correct anything it misread, right on the plan. It usually takes a minute." },
  { n: "III", title: "Send the apartment", text: "The tour opens in a browser, on a phone or a laptop. Your buyer installs nothing." },
];

function Cta() {
  return (
    <div className="v2-cta">
      <a className="v2-btn" href={CTA.href}>
        {CTA.label}
      </a>
      <span className="v2-cta-note">PDF, JPG or PNG. The first plan is free.</span>
    </div>
  );
}

export default function BrochurePage() {
  return (
    <div className={`v2 ${bodoni.variable} ${jost.variable}`}>
      <Reveal />

      <header className="v2-header">
        <a href="/v2" className="v2-logo">
          AXON
        </a>
        <nav className="v2-nav" aria-label="Page">
          <a href="#v2-how">How it works</a>
          <a href="#v2-finishes">Finishes</a>
          <a href={SIGN_IN.href}>{SIGN_IN.label}</a>
        </nav>
      </header>

      <main>
        <section className="v2-hero" aria-labelledby="v2-title">
          <i className="v2-rule v2-rule-h v2-hero-rule-top" aria-hidden="true" />
          <i className="v2-rule v2-rule-v v2-hero-rule-mid" aria-hidden="true" />
          <i className="v2-rule v2-rule-h v2-hero-rule-bottom" aria-hidden="true" />

          <div className="v2-hero-plan">
            <span className="v2-corner v2-corner-out-tl">Floor plan</span>
            <span className="v2-corner v2-corner-out-tr">What you have</span>
            <div className="v2-hero-panel">
              <PlanDrawing className="v2-plan" labels title="Floor plan of the sample apartment" />
              <p className="v2-overlay" aria-hidden="true">
                Lines.
              </p>
            </div>
            <span className="v2-corner v2-corner-out-bl">Sample unit</span>
            <span className="v2-corner v2-corner-out-br">What they need</span>
          </div>

          <div className="v2-hero-right">
            <div className="v2-hero-render">
              <div className="v2-hero-labels" aria-hidden="true">
                <span>Read</span>
                <span>Raised</span>
                <span>Sent</span>
              </div>
              <img src={finishSrc("scandi")} alt="The same apartment built in 3D, furnished" />
              <p className="v2-giant" aria-hidden="true">
                Rooms.
              </p>
            </div>
            <div className="v2-hero-copy">
              <p className="v2-caps">From the plan you already have</p>
              <h1 id="v2-title" className="v2-title">
                AXON
              </h1>
              <p className="v2-lead">
                Your buyer can’t read a floor plan. Upload it, and AXON builds the apartment they can walk through. You
                send it as a link.
              </p>
              <Cta />
            </div>
          </div>

          <ul className="v2-theses">
            <li>
              <span className="v2-square" aria-hidden="true" />
              Reads walls, doors and windows
            </li>
            <li>
              <span className="v2-square" aria-hidden="true" />
              Builds every room in 3D
            </li>
            <li>
              <span className="v2-square" aria-hidden="true" />
              Opens from a link
            </li>
          </ul>
        </section>

        <Assembly />

        <section className="v2-spread v2-problem" data-rules aria-labelledby="v2-problem-title">
          <i className="v2-rule v2-rule-h v2-spread-top" aria-hidden="true" />
          <span className="v2-corner v2-corner-sec">The problem</span>
          <h2 id="v2-problem-title" className="v2-quote">
            Architects read plans. Everyone else reads rooms.
          </h2>
          <div className="v2-problem-body">
            <p>
              A floor plan asks the buyer to translate lines into walls, arcs into doors, numbers into space. Most
              people can’t, and the ones who can still hesitate. AXON does the translation once, from the drawing you
              already have, and gives every buyer the same clear picture.
            </p>
            <ul className="v2-gives" aria-label="What your buyer gets">
              {GIVES.map((g) => (
                <li key={g}>
                  <span className="v2-square" aria-hidden="true" />
                  {g}
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="v2-how" className="v2-spread v2-how" data-rules aria-labelledby="v2-how-title">
          <i className="v2-rule v2-rule-h v2-spread-top" aria-hidden="true" />
          <span className="v2-corner v2-corner-sec">Method</span>
          <h2 id="v2-how-title" className="v2-h2">
            Three pages to a finished tour
          </h2>
          <ol className="v2-columns">
            {STEPS.map((s) => (
              <li key={s.n}>
                <i className="v2-rule v2-rule-v v2-col-rule" aria-hidden="true" />
                <span className="v2-roman" aria-hidden="true">
                  {s.n}
                </span>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="v2-finishes" className="v2-spread v2-finish-sec" data-rules aria-labelledby="v2-finish-title">
          <i className="v2-rule v2-rule-h v2-spread-top" aria-hidden="true" />
          <span className="v2-corner v2-corner-sec">Finishes</span>
          <h2 id="v2-finish-title" className="v2-h2">
            One layout, three ways to live in it
          </h2>
          <Finishes />
        </section>

        <section className="v2-spread v2-buyers" data-rules aria-labelledby="v2-buyers-title">
          <i className="v2-rule v2-rule-h v2-spread-top" aria-hidden="true" />
          <span className="v2-corner v2-corner-sec">For buyers</span>
          <div className="v2-buyers-grid">
            <h2 id="v2-buyers-title" className="v2-quote v2-quote-dark">
              Bought off-plan? Look inside.
            </h2>
            <p>
              Upload the plan from your contract. Walk from the kitchen to the bedroom, try a finish, see where the
              sofa goes, long before the walls are up.
            </p>
          </div>
        </section>

        <section className="v2-close" data-rules aria-labelledby="v2-close-title">
          <i className="v2-rule v2-rule-h v2-spread-top" aria-hidden="true" />
          <h2 id="v2-close-title" className="v2-close-title">
            Send the apartment, not the drawing.
          </h2>
          <Cta />
        </section>
      </main>

      <footer className="v2-footer">
        <span>AXON</span>
        <span>Plan to interior</span>
        <a href={SIGN_IN.href}>{SIGN_IN.label}</a>
      </footer>
    </div>
  );
}
