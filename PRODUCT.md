# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **First: property developers and their sales teams.** They sell apartments off-plan, from floor plans. Their buyers cannot read a technical drawing, so a plan does not sell the apartment. Their job: show the buyer what the apartment will actually be, and send it the same way they send a price — as a link.
- **Second: private buyers and owners.** People choosing or already holding an apartment who want to see it in 3D and try a finish before committing money to it.

## Product Purpose

AXON turns an ordinary apartment floor plan into a 3D tour. The visitor should understand in five seconds what AXON is and that it removes their problem: a plan that nobody can read becomes an apartment anyone can walk through.

## Positioning

The input is the floor plan the developer already has — a sales layout or a technical drawing. AXON reads the drawing itself (walls, doors, windows), so no 3D modeller and no manual rebuild stands between the plan and the tour.

## Operating Context

1. Upload a plan: PDF, JPG or PNG; developer sales layouts and technical drawings both work.
2. AXON detects walls, doors and windows and shows what it found; the user fixes any mistakes directly on the plan (usually about a minute).
3. The result is a 3D tour that opens by link in a browser, on a phone or a desktop, with nothing to install.

## Capabilities and Constraints

- 3D tour: orbit and overhead view; first-person walk through the rooms (WASD / click); three interior finishes on the same layout (Scandinavian, Loft, Minimalism); share link that opens on a phone.
- Free trial for one plan at full quality; paid subscription unlocks unlimited plans, first-person walk and client links.
- The site is pre-launch (launch planned 2–3 months after 2026-09); pages describe these capabilities as available, per the user's instruction.
- Marketing pages are in English.

## Brand Commitments

- Name: **AXON** (from axonometry — the view the apartment renders are shot in).
- Voice: short statements with character; no hype, no pathos, no advertising slogans.
- Never: purple gradients, glossy 3D spheres, stock smiling people, everything-rounded UI, feature-icon grids, Inter or system fonts, rainbow palettes.
- The scroll-driven apartment assembly sequence is part of every landing design.

## Evidence on Hand

- Apartment assembly sequence rendered by the user in Blender Cycles: 78 WebP frames, `apps/frontend/public/hero/w1920` (desktop) and `w1100` (mobile); sources in `D:\WORK\FOR_MY_WEBSITE\frames`.
- The same apartment in three finishes, same camera: `apps/frontend/public/hero/styles/{scandi,loft,minimalism}_{w1920,w1100}.webp`.
- Reference catalog of liked sites with per-site analysis: `D:\WORK\FOR_MY_WEBSITE\ref-catalog` (http://localhost:4180).
- No customers, testimonials, statistics, press or confirmed prices exist. Do not fabricate them.

## Product Principles

1. The plan becomes the apartment — every page proves this transformation, not just claims it.
2. Speak to the person selling the apartment first; the buyer they sell to is the reason.
3. Nothing to install, nothing to learn: a link is the deliverable.
4. Honest about the step where a human checks the AI's detection.
