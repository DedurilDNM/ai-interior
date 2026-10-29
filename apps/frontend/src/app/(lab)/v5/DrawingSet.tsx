import { CTA_BY_LANG, type Lang, SIGN_IN_BY_LANG } from "@/components/lab/content";
import LangSwitch from "@/components/lab/LangSwitch";
import PlanDrawing from "@/components/lab/PlanDrawing";

import Assembly from "./Assembly";
import { COPY } from "./copy";
import Coords from "./Coords";
import { v5FontClass } from "./fonts";
import { Arrow, RegMark, SheetFrame, Terrain } from "./parts";
import Schedule from "./Schedule";
import Steps from "./Steps";
import "./v5.css";

/** Ячейка штампа с языком листа: текущий код залит, второй — ссылка. */
function LangCell({ lang }: { lang: Lang }) {
  const t = COPY[lang].lang;
  return (
    <div className="v5-lang-cell">
      <span className="v5-lang-box">
        <span className="v5-lang-now">{lang === "ru" ? "ru" : "en"}</span>
        <LangSwitch to={t.to} lang={t.other} className="v5-lang-other">
          {t.label}
        </LangSwitch>
      </span>
      <kbd className="v5-kbd">L</kbd>
    </div>
  );
}

export default function DrawingSet({ lang }: { lang: Lang }) {
  const t = COPY[lang];
  const cta = CTA_BY_LANG[lang];
  const signIn = SIGN_IN_BY_LANG[lang];
  const home = lang === "ru" ? "/v5/ru" : "/v5";

  const Cta = ({ note = true }: { note?: boolean }) => (
    <div className="v5-cta-row">
      <a className="v5-cta" href={cta.href}>
        <span>{cta.label}</span>
        <span className="v5-cta-cell">
          <Arrow />
        </span>
      </a>
      {note && <p className="v5-cta-note">{t.hero.note}</p>}
    </div>
  );

  return (
    <div lang={lang} className={`v5 ${v5FontClass(lang)}`}>
      <header className="v5-title-block">
        <a className="v5-logo" href={home}>
          AXON
        </a>
        <span className="v5-sheet-no">{t.sheet.no}</span>
        <LangCell lang={lang} />
        <a className="v5-titleblock-link" href={signIn.href}>
          {t.sheet.signIn}
        </a>
      </header>

      <main>
        <section className="v5-hero" aria-labelledby="v5-title">
          <Terrain className="v5-hero-terrain" />
          <Coords />
          <SheetFrame className="v5-hero-sheet">
            <span className="v5-coord v5-coord-tl">[0,246]</span>
            <span className="v5-coord v5-coord-tr">[2303,0]</span>
            <span className="v5-coord v5-coord-bl">[0,544]</span>
            <RegMark className="v5-reg-tr" />
            <div className="v5-guides" aria-hidden="true">
              <i />
              <i />
              <i />
            </div>
            <div className="v5-hero-copy">
              <h1 id="v5-title">{t.hero.title}</h1>
              <p className="v5-lead">{t.hero.lead}</p>
              <Cta />
            </div>
            <figure className="v5-hero-plan">
              <PlanDrawing className="v5-plan" lang={lang} route detect dims title={t.hero.planTitle} />
              <figcaption>
                <span>[{t.hero.caption.d}]</span>
                {t.hero.caption.dText}
                <span>[{t.hero.caption.w}]</span>
                {t.hero.caption.wText}
              </figcaption>
            </figure>
          </SheetFrame>
        </section>

        <Assembly lang={lang} />

        <section className="v5-section v5-problem" aria-labelledby="v5-problem-title">
          <div className="v5-section-head">
            <span className="v5-section-no">[01]</span>
            <h2 id="v5-problem-title">{t.problem.title}</h2>
          </div>
          <div className="v5-problem-grid">
            <p>{t.problem.text}</p>
            <dl className="v5-gets">
              {t.problem.gets.map(([term, desc]) => (
                <div key={term}>
                  <dt>{term}</dt>
                  <dd>{desc}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section className="v5-section" aria-labelledby="v5-how-title">
          <div className="v5-section-head">
            <span className="v5-section-no">[02]</span>
            <h2 id="v5-how-title">{t.how.title}</h2>
          </div>
          <Steps lang={lang} />
        </section>

        <section className="v5-section v5-finishes" aria-labelledby="v5-finish-title">
          <div className="v5-section-head">
            <span className="v5-section-no">[03]</span>
            <h2 id="v5-finish-title">{t.finish.title}</h2>
          </div>
          <Schedule lang={lang} />
        </section>

        <section className="v5-section v5-buyers" aria-labelledby="v5-buyers-title">
          <div className="v5-section-head">
            <span className="v5-section-no">[04]</span>
            <h2 id="v5-buyers-title">{t.buyers.title}</h2>
          </div>
          <p className="v5-buyers-text">{t.buyers.text}</p>
        </section>

        <section className="v5-close" aria-labelledby="v5-close-title">
          <Terrain className="v5-close-terrain" />
          <div className="v5-close-inner">
            <h2 id="v5-close-title">{t.close.title}</h2>
            <Cta />
          </div>
        </section>
      </main>

      <footer className="v5-footer">
        <span>AXON</span>
        <span>{t.footer.sheet}</span>
        <a href={signIn.href}>{t.sheet.signIn}</a>
      </footer>
    </div>
  );
}
