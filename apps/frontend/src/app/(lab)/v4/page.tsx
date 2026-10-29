import type { Metadata } from "next";

import { CTA, SIGN_IN, finishSrc } from "@/components/lab/content";

import Assembly from "./Assembly";
import Finishes from "./Finishes";
import { azeret } from "./fonts";
import Nav from "./Nav";
import { BlockLogo, ConcreteField, OakField } from "./parts";
import "./v4.css";

export const metadata: Metadata = {
  title: "AXON — Workshop",
  description: "AXON turns the floor plan you already have into a 3D apartment your buyer can walk through.",
};

const ROWS = [
  { step: "01", you: "Upload the plan", axon: "Reads the drawing: PDF, JPG or PNG", time: "seconds" },
  { step: "02", you: "Check what it found", axon: "Marks every wall, door and window", time: "about a minute" },
  { step: "03", you: "Send the link", axon: "Serves the tour in the browser", time: "one click" },
];

const GETS = [
  ["a link", "not a file to download"],
  ["orbit and top-down", "the whole apartment at once"],
  ["a first-person walk", "kitchen to bedroom, at eye level"],
  ["three finishes", "one layout, three ways to live"],
];

export default function WorkshopPage() {
  return (
    <div className={`v4 ${azeret.variable}`}>
      <p className="v4-bar">
        <span>the first plan is free, at full quality</span>
        <span>pdf · jpg · png</span>
      </p>

      <header className="v4-header">
        <span className="v4-header-side">floor plan to 3D tour</span>
        <BlockLogo />
        <a className="v4-header-side v4-header-end" href={SIGN_IN.href}>
          {SIGN_IN.label.toLowerCase()}
        </a>
      </header>

      <Nav signIn={{ label: "sign in", href: SIGN_IN.href }} />

      <main>
        <section id="v4-tour" className="v4-hero" aria-labelledby="v4-title">
          <ConcreteField className="v4-hero-concrete" tone="dark" />
          <OakField className="v4-hero-oak" />
          <img className="v4-hero-render" src={finishSrc("scandi")} alt="The sample apartment built in 3D and furnished" />
          <div className="v4-hero-copy">
            <h1 id="v4-title">
              Plans go in.
              <br />
              Apartments come out.
            </h1>
            <p>
              Your buyer can’t read a drawing. AXON reads it for them and builds the rooms — you send the result as a
              link.
            </p>
            <a className="v4-btn" href={CTA.href}>
              {CTA.label}
            </a>
          </div>
        </section>

        <Assembly />

        <section className="v4-problem">
          <h2>A plan is a set of instructions. Nobody buys instructions.</h2>
          <p>
            Lines, arcs and square metres are precise and unreadable. The buyer who can’t picture the flat waits, asks
            for a show apartment, or buys the one they could see. AXON removes the guesswork from the drawing you
            already own.
          </p>
          <dl className="v4-gets">
            {GETS.map(([term, def]) => (
              <div key={term}>
                <dt>{term}</dt>
                <dd>{def}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section id="v4-finishes" className="v4-section v4-finish-sec" aria-labelledby="v4-finish-title">
          <div className="v4-section-head">
            <h2 id="v4-finish-title">Three finishes, one layout</h2>
            <p>Same walls, same camera. Your buyer picks the one they would move into.</p>
          </div>
          <Finishes />
        </section>

        <section id="v4-process" className="v4-section" aria-labelledby="v4-process-title">
          <div className="v4-section-head">
            <h2 id="v4-process-title">The work order</h2>
            <p>Three steps. One of them is yours.</p>
          </div>
          <table className="v4-table">
            <thead>
              <tr>
                <th scope="col">step</th>
                <th scope="col">you</th>
                <th scope="col">axon</th>
                <th scope="col">takes</th>
              </tr>
            </thead>
            <tbody>
              {ROWS.map((r) => (
                <tr key={r.step}>
                  <td>{r.step}</td>
                  <td>{r.you}</td>
                  <td>{r.axon}</td>
                  <td>{r.time}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section id="v4-buyers" className="v4-section v4-buyers" aria-labelledby="v4-buyers-title">
          <div className="v4-buyers-grid">
            <h2 id="v4-buyers-title">Bought off-plan? Walk in early.</h2>
            <p>
              Upload the plan from your contract. Stand in the kitchen, look down the hall, try a finish and see where
              the sofa goes — long before the walls exist.
            </p>
          </div>
        </section>

        <section className="v4-close">
          <OakField className="v4-close-oak" planks={5} />
          <div className="v4-close-copy">
            <h2>Send an apartment, not a PDF.</h2>
            <a className="v4-btn v4-btn-light" href={CTA.href}>
              {CTA.label}
            </a>
            <p>the first plan is free, at full quality</p>
          </div>
        </section>
      </main>

      <footer className="v4-footer">
        <span>axon</span>
        <span>floor plan to 3D tour</span>
        <a href={SIGN_IN.href}>sign in</a>
      </footer>
    </div>
  );
}
