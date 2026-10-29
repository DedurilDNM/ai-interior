"use client";

import { useState } from "react";

import AssemblyStage from "./AssemblyStage";
import { copy, Lang, STYLE_SLUGS, StyleSlug } from "./copy";

const APP_URL = "/projects";
const CONTACT = "hello@axon.studio";

export default function Landing() {
  const [lang, setLang] = useState<Lang>("ru");
  const [style, setStyle] = useState<StyleSlug>("scandi");
  const t = copy[lang];

  return (
    <div className="ax">
      <header className="ax-header ax-shell">
        <a className="ax-wordmark" href="/">
          AXON
        </a>
        <nav className="ax-nav">
          <a href="#how">{t.nav.how}</a>
          <a href="#styles">{t.nav.styles}</a>
          <a href="#pricing">{t.nav.pricing}</a>
        </nav>
        <div className="ax-lang">
          {(["ru", "en"] as const).map((code) => (
            <button
              key={code}
              type="button"
              aria-pressed={lang === code}
              onClick={() => setLang(code)}
            >
              {code.toUpperCase()}
            </button>
          ))}
        </div>
        <a className="ax-btn ax-btn-ghost" href={APP_URL}>
          {t.signIn}
        </a>
      </header>

      <section className="ax-hero ax-shell">
        <h1>{t.heroTitle}</h1>
        <p className="ax-hero-sub">{t.heroSub}</p>
        <div className="ax-hero-actions">
          <a className="ax-btn ax-btn-primary" href={APP_URL}>
            {t.heroCta}
          </a>
          <a className="ax-btn ax-btn-ghost" href="#styles">
            {t.heroSecondary}
          </a>
        </div>
      </section>

      <AssemblyStage captions={t.captions} />

      <section className="ax-styles" id="styles">
        <div className="ax-shell ax-styles-grid">
          <div>
            <h2>{t.stylesTitle}</h2>
            <p className="ax-styles-lead">{t.stylesLead}</p>

            <div className="ax-switcher">
              {STYLE_SLUGS.map((slug) => (
                <button
                  key={slug}
                  type="button"
                  aria-pressed={style === slug}
                  onClick={() => setStyle(slug)}
                >
                  {t.styleNames[slug]}
                </button>
              ))}
            </div>
          </div>

          <div className="ax-style-frame">
            {STYLE_SLUGS.map((slug) => (
              <img
                key={slug}
                src={`/hero/styles/${slug}_w1920.webp`}
                srcSet={`/hero/styles/${slug}_w1100.webp 1100w, /hero/styles/${slug}_w1920.webp 1920w`}
                sizes="(max-width: 760px) 133vw, min(81vw, 920px)"
                alt={t.styleNames[slug]}
                data-active={style === slug}
                loading={slug === "scandi" ? "eager" : "lazy"}
              />
            ))}
          </div>
        </div>
      </section>

      <section className="ax-how" id="how">
        <div className="ax-shell">
          <h2>{t.howTitle}</h2>
          <ol className="ax-steps">
            {t.steps.map((step, i) => (
              <li className="ax-step" key={step.h}>
                <div className="ax-step-n">{i + 1}</div>
                <div>
                  <h3>{step.h}</h3>
                  <p>{step.p}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="ax-get">
        <div className="ax-shell">
          <h2>{t.getTitle}</h2>
          <ul className="ax-get-list">
            {t.getItems.map((item) => (
              <li key={item.h}>
                <h3>{item.h}</h3>
                <p>{item.p}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="ax-pricing" id="pricing">
        <div className="ax-shell">
          <h2>{t.pricingTitle}</h2>
          <div className="ax-plans">
            {t.plans.map((plan) => (
              <div
                className={`ax-plan${plan.featured ? " ax-plan-featured" : ""}`}
                key={plan.name}
              >
                <h3>{plan.name}</h3>
                <div className="ax-plan-price">
                  {plan.price} <span>{plan.note}</span>
                </div>
                <ul>
                  {plan.items.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
                <a
                  className={`ax-btn ${
                    plan.featured ? "ax-btn-primary" : "ax-btn-ghost"
                  }`}
                  href={APP_URL}
                >
                  {plan.cta}
                </a>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="ax-footer">
        <div className="ax-shell">
          <h2>{t.footerTitle}</h2>
          <p className="ax-footer-lead">{t.footerLead}</p>
          <a className="ax-footer-mail" href={`mailto:${CONTACT}`}>
            {CONTACT}
          </a>
          <div className="ax-footer-base">
            <span>AXON</span>
            <span>{t.footerNote}</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
