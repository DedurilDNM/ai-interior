import { CTA_BY_LANG, type Lang, SIGN_IN_BY_LANG } from "@/components/lab/content";
import LangSwitch from "@/components/lab/LangSwitch";

import Assembly from "./Assembly";
import { COPY } from "./copy";
import Finishes from "./Finishes";
import { V3_FONT } from "./fonts";
import { Monogram, Paren, SkyShapes } from "./parts";
import "./v3.css";

export default function Poster({ lang }: { lang: Lang }) {
  const t = COPY[lang];
  const cta = CTA_BY_LANG[lang];
  const signIn = SIGN_IN_BY_LANG[lang];

  const Cta = () => (
    <a className="v3-cta" href={cta.href}>
      {cta.label}
    </a>
  );

  return (
    <div lang={lang} className={`v3 ${V3_FONT[lang].variable}`}>
      <main>
        <section className="v3-poster v3-hero" aria-labelledby="v3-title">
          <SkyShapes />
          <div className="v3-topline">
            <a href="#v3-how">( {t.top.how} )</a>
            <div className="v3-topline-end">
              <LangSwitch to={t.lang.to} lang={t.lang.other} className="v3-lang">
                ( {t.lang.label} )<kbd className="v3-key">L</kbd>
              </LangSwitch>
              <a href={signIn.href}>( {signIn.label} )</a>
            </div>
          </div>
          <h1 id="v3-title" className="v3-poster-head v3-hero-words">
            {t.hero.words.map((w, i) => (
              <span key={i}>{w}</span>
            ))}
          </h1>
          <div className="v3-hero-center">
            <Monogram className="v3-hero-mono" title="AXON" />
            <p className="v3-wordmark">AXON</p>
            <p className="v3-hero-line">{t.hero.line}</p>
          </div>
          <div className="v3-poster-foot">
            <Paren label={t.hero.upload.label}>
              {t.hero.upload.a}
              <br />
              {t.hero.upload.b}
            </Paren>
            <Cta />
            <Paren label={t.hero.send.label}>
              {t.hero.send.a}
              <br />
              {t.hero.send.b}
            </Paren>
          </div>
        </section>

        <Assembly lang={lang} />

        <section className="v3-poster v3-red" aria-labelledby="v3-problem">
          <h2 id="v3-problem" className="v3-giant">
            {t.problem.giant.map((line, i) => (
              <span key={i}>{line}</span>
            ))}
          </h2>
          <div className="v3-poster-foot">
            <Paren label={t.problem.left.label}>{t.problem.left.text}</Paren>
            <p className="v3-foot-center v3-foot-strong">{t.problem.center}</p>
            <Paren label={t.problem.right.label}>{t.problem.right.text}</Paren>
          </div>
        </section>

        <section id="v3-how" className="v3-poster v3-teal" aria-labelledby="v3-how-title">
          <h2 id="v3-how-title" className="v3-poster-head">
            {t.how.head.map((w, i) => (
              <span key={i}>{w}</span>
            ))}
          </h2>
          <ol className="v3-how">
            {t.how.steps.map((s, i) => (
              <li key={s.label}>
                <span className="v3-how-n" aria-hidden="true">
                  {i + 1}
                </span>
                <Paren label={s.label} />
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="v3-poster v3-deep" aria-label={t.finish.section}>
          <Finishes lang={lang} />
        </section>

        <section className="v3-poster v3-rust" aria-labelledby="v3-gets">
          <h2 id="v3-gets" className="v3-sr">
            {t.gets.heading}
          </h2>
          <ul className="v3-stack">
            {t.gets.items.map((g) => (
              <li key={g}>{g}</li>
            ))}
          </ul>
          <div className="v3-poster-foot">
            <Paren label={t.gets.left.label}>{t.gets.left.text}</Paren>
            <p className="v3-foot-center">{t.gets.center}</p>
            <Paren label={t.gets.right.label}>{t.gets.right.text}</Paren>
          </div>
        </section>

        <section className="v3-poster v3-close" aria-labelledby="v3-close-title">
          <SkyShapes className="v3-shapes-close" />
          <div className="v3-hero-center">
            <Monogram className="v3-close-mono" />
            <h2 id="v3-close-title" className="v3-close-title">
              {t.close.title}
            </h2>
          </div>
          <div className="v3-poster-foot">
            <Paren label={t.close.left.label}>{t.close.left.text}</Paren>
            <Cta />
            <Paren label={t.close.right.label}>
              <a href={signIn.href}>{signIn.label}</a>
            </Paren>
          </div>
        </section>
      </main>
    </div>
  );
}
