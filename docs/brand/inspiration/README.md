# Mycelium Mood Board & Visual Inspiration

Curated visual reference wall for **Mycelium** — an AI organism that grows a team of specialist agents inside a small business, paired with a glass-box dashboard.

- **Total curated shots:** 45 (sorted into `sites/`, `product-ui/`, `type/`, `colour/`, `motion-stills/`)
- **Visual board:** Open [board.html](./board.html) or view the rendered overview [board.png](./board.png)
- **Rule:** **Never copy assets, illustrations, or copy.** Every reference below names the exact **structural** principle to borrow (grid math, type scale, UI framing, surface/colour discipline, or film thumbnail pacing).

---

## Capture notes & skipped / gated targets

- **Viewport & cropping:** Live web captures were taken at `1440×900` via Playwright (`playwright-core` + local Chromium 1255); `--full` long pages were capped/cropped to `≤5000 px` height. (`brand/tools/shot.mjs` resolves local files via `pathToFileURL`, so live URLs were captured with an equivalent Playwright script and `board.html` was rendered to `board.png` via `node tools/shot.mjs`.)
- **Mobbin (`mobbin.com`):** Public landing page captured (`product-ui/mobbin-discover.png`), but inner screen galleries and dashboard flows require login — skipped behind-login screens.
- **Godly (`godly.website`):** Redirects to `https://recent.design/?ref=godly` — captured as `sites/godly-index.png`.
- **Arc (`arc.net`):** Arc has transitioned to Dia; `arc.net/` and `arc.net/max` both serve the farewell letter. Kept once (`sites/arc-home.png`) for its hand-signed margin annotations on dark ground; skipped duplicate sub-routes.
- **Samsung Galaxy S:** `galaxy-s25-ultra` now displays a "sold out" banner; captured the live flagship `galaxy-s26-ultra` launch page instead (`sites/samsung-galaxy-s.png`).
- **YouTube launch films (`motion-stills/`):** Headless Chromium hit skeleton loaders or bot-verification gates on full `/watch` pages, and several older 2016–2024 Apple/Samsung IDs from `docs/brand/ad-teardown.md` (`TX9qSaGXFyg`, `GeoUELDgyM4`, `f1VEks-QQ4Y`, `K3w8l8h4lbc`, `ZT3u0okgXfk`, `KzVj1m_8WwI`, `wiXh3jXw7v0`) returned HTTP 403/404 (private or removed). For the 8 verified live launch films below, we link the watch URLs and store only their official `1280×720` thumbnails (`maxresdefault.jpg`).

---

## 01 · `sites/` — Landing & Launch Architecture (13 shots)

### 1. `sites/apple-iphone.png` (`1440×5000`)
- **Link:** https://www.apple.com/iphone/
- **Why it's here:** Benchmark for turning a multi-SKU hardware family into an unhurried editorial scroll without clutter.
- **Borrow (structural):** Sub-nav product icon strip directly under a single-row global bar, followed by a single-focus hero with 60%+ clean ground and a strict two-button CTA pair (solid primary pill + outlined/text secondary).

### 2. `sites/apple-macbook-pro.png` (`1440×3885`)
- **Link:** https://www.apple.com/macbook-pro/
- **Why it's here:** Pro-grade dark launch pacing where pure black acts as a theatrical stage for hardware and numbers.
- **Borrow (structural):** Twin side-by-side comparison hero on pure `#000` with centered mono-like micro-eyebrow (`New`), bold display title, 2-line proof copy, and vertical spec stacks separated by generous negative space rather than card boxes.

### 3. `sites/apple-vision-pro.png` (`1440×5000`)
- **Link:** https://www.apple.com/apple-vision-pro/
- **Why it's here:** Demonstrates how to introduce an unfamiliar, slightly sci-fi category ("spatial computing" / "an AI fungus") with calm, human warmth.
- **Borrow (structural):** Full-bleed human-anchored hero with bottom-pinned typography lockup (product mark left, two pill CTAs right) that keeps the upper 70% of the viewport uninterrupted for the visual focal point.

### 4. `sites/samsung-galaxy-s.png` (`1440×5000`)
- **Link:** https://www.samsung.com/us/smartphones/galaxy-s26-ultra/
- **Why it's here:** High-contrast flagship consumer launch page mixing editorial photography with feature-band rhythm.
- **Borrow (structural):** Asymmetric 40/60 hero split (left-aligned product lockup + AI badge + pricing line over a dark gradient edge, right-aligned macro photography) followed by alternating light/dark feature chapters.

### 5. `sites/anthropic-home.png` (`1440×3296`)
- **Link:** https://www.anthropic.com/
- **Why it's here:** Closest tone-neighbour for calm, trustworthy AI authority without cyber-slop or glowing purple brains.
- **Borrow (structural):** Editorial masthead sitting above a warm paper ground, a single thesis-statement H1 at generous line-height, and a rounded full-width media card below the fold carrying one centered serif headline and two quiet actions.

### 6. `sites/claude-product.png` (`1440×4238`)
- **Link:** https://claude.com/
- **Why it's here:** Product landing page for an AI collaborator aimed at everyday problem solvers rather than ML engineers.
- **Borrow (structural):** 50/50 split above the fold: calm serif headline + ultra-clean action card on warm bone left, paired with a tactile, real-world editorial photograph on the right (grounding software in human environments, just like Mycelium's kitchen/business context).

### 7. `sites/linear-home.png` (`1440×5000`)
- **Link:** https://linear.app/
- **Why it's here:** Gold standard for dark-mode B2B product storytelling where the software itself is the hero artwork.
- **Borrow (structural):** Top announcement ribbon → tight left-aligned H1 (max 2 lines) → immediate high-resolution product frame bleeding cleanly into the dark ground with subtle 1px inner borders and a low-contrast bottom fade.

### 8. `sites/vercel-home.png` (`1440×5000`)
- **Link:** https://vercel.com/
- **Why it's here:** Swiss-grid architectural discipline explicitly framed around "Agentic Infrastructure".
- **Borrow (structural):** Visible 1px hairline structural grid (`#eaeaea` on light / `#262a24` on soil) that aligns hero type, centerpiece geometric emblem, micro-annotations on the right rail, and a monochrome customer logo strip into one unified chassis.

### 9. `sites/stripe-home.png` (`1440×5000`)
- **Link:** https://stripe.com/
- **Why it's here:** Masterclass in making complex financial infrastructure (reconciliation, payouts, multi-entity flows) feel kinetic and legible to small and large businesses alike.
- **Borrow (structural):** Single diagonal colour ribbon acting as a kinetic stage behind a crisp white content grid, paired with live numeric telemetry (`Global GDP running on Stripe`) in tabular monospace directly above the H1.

### 10. `sites/raycast-home.png` (`1440×5000`)
- **Link:** https://www.raycast.com/
- **Why it's here:** High-craft dark launch page that uses one intense colour focal point to anchor a centered typographic punchline.
- **Borrow (structural):** Centered 3-word display headline over a single radial light/colour focal object (aligning directly with Mycelium's "at most one glowing thing per frame" rule), capped by a quiet pill badge below the CTA for new agent announcements.

### 11. `sites/arc-home.png` (`1440×5000`)
- **Link:** https://arc.net/
- **Why it's here:** Proof that warm, hand-drawn human signatures and plain-spoken copy can live on a dark, polished software page without feeling childish.
- **Borrow (structural):** Crisp centered serif lockup flanked by faint, handwritten margin signatures scattered in low-opacity bone ink around the perimeter — directly validates Mycelium's pairing of Instrument Serif with Kalam/rough.js margin scribbles.

### 12. `sites/godly-index.png` (`1440×900`)
- **Link:** https://godly.website/ (redirects to https://recent.design/?ref=godly)
- **Why it's here:** Live pulse of contemporary web craft, dense curation grids, and micro-navigation.
- **Borrow (structural):** Left-rail taxonomy filter + tight multi-aspect masonry showcase where every card keeps zero drop-shadow and relies solely on subtle border radius and crisp 12px spacing.

### 13. `sites/awwwards-sotd.png` (`1440×900`)
- **Link:** https://www.awwwards.com/websites/sites_of_the_day/
- **Why it's here:** Curated benchmark for bold typographic heroes, editorial pacing, and award-level art direction.
- **Borrow (structural):** Tight 3-column showcase grid with compact metadata footers (`Creator · Tag · Score`) directly below 16:10 thumbnails—useful structure for Mycelium's case-study / agent-cell card galleries.

---

## 02 · `product-ui/` — Framing Software, Dashboards & Agent Glass Boxes (10 shots)

### 14. `product-ui/linear-ui-stage.png` (`1440×900`)
- **Link:** https://linear.app/
- **Why it's here:** Shows how to present a dense operational workspace on a landing page without overwhelming the eye.
- **Borrow (structural):** Dimmed sidebar chrome + one sharply illuminated focal panel (live issue/agent activity stream) anchored above a clean monochrome trust bar.

### 15. `product-ui/linear-agents-ui.png` (`1440×900`)
- **Link:** https://linear.app/agents
- **Why it's here:** Direct category peer: framing AI agents as "colleagues" working transparently inside an existing workspace.
- **Borrow (structural):** Tight centered H1 (`Artificial colleagues. Natural collaboration.`) + single video-play pill above a 3-column dark card strip where each card frames one concrete agent prompt/action in muted monochrome UI.

### 16. `product-ui/linear-changelog.png` (`1440×900`)
- **Link:** https://linear.app/changelog
- **Why it's here:** Benchmark for showing real software artifacts inside an editorial timeline (great for Mycelium's audit log / "shows its working" storytelling).
- **Borrow (structural):** Two-column asymmetric layout: sticky/pinned mono date rail on the left (`20%`), wide cropped UI visual + short plain-language summary on the right (`80%`).

### 17. `product-ui/claude-code-ui.png` (`1440×900`)
- **Link:** https://claude.com/product/claude-code
- **Why it's here:** Best-in-class glass-box agent presentation — showing an agent's reasoning steps, tool calls, and diff cleanly on warm paper.
- **Borrow (structural):** 35/65 split: editorial serif title + direct download/docs CTA on the left; a real, un-skewed light-mode window on the right showing an explicit step-by-step agent trace (`Read 2 files → Run agent → Root cause`) with subtle colour-coded status pills.

### 18. `product-ui/stripe-payments-ui.png` (`1440×900`)
- **Link:** https://stripe.com/payments
- **Why it's here:** Shows how to turn dry financial numbers (invoices, payouts, line items) into tactile, scannable UI objects.
- **Borrow (structural):** Layered floating UI cards (selector left, invoice summary right) with generous internal padding, clear tabular currency figures, and restrained blue highlight only on the active choice.

### 19. `product-ui/stripe-billing-ui.png` (`1440×900`)
- **Link:** https://stripe.com/billing
- **Why it's here:** Clean comparison and usage-metering layout directly relevant to transparent agent budgets and token/task limits.
- **Borrow (structural):** Recessed soft-tint container holding a crisp white interactive pricing/tier card, paired with explicit usage breakdown lines (`API requests`, `Bandwidth`, `Estimated monthly total`) in tabular alignment.

### 20. `product-ui/vercel-observability-ui.png` (`1440×900`)
- **Link:** https://vercel.com/products/observability
- **Why it's here:** Glass-box telemetry aesthetic: sparse, architectural data visualization without noisy dashboard widgets.
- **Borrow (structural):** Full-bleed hairline coordinate grid where a single crisp line-chart trend and one floating hover tooltip (`Visitors · 591,727`) carry the entire visual weight behind left-aligned hero typography.

### 21. `product-ui/raycast-pro-ui.png` (`1440×900`)
- **Link:** https://www.raycast.com/pro
- **Why it's here:** Dramatic product-tier framing using depth-of-field motion blur behind a crisp centered glass-like lockup.
- **Borrow (structural):** Shallow-depth abstract backdrop behind a razor-sharp centered stack (icon badge → headline → 2-line subhead → single pill CTA → micro price note), keeping text contrast above 12:1 via subtle radial vignette.

### 22. `product-ui/dribbble-dashboards.png` (`1440×900`)
- **Link:** https://dribbble.com/search/dashboard-ui
- **Why it's here:** Broad survey of current B2B dashboard idioms — useful both for layout cues and for spotting clichés to avoid (over-decorated gradients, fake KPI sparklines).
- **Borrow (structural):** Card-density discipline in the strongest dark/light enterprise shots: 3-column KPI top strip, single dominant chart/feed pane, and persistent narrow left icon-rail navigation.

### 23. `product-ui/mobbin-discover.png` (`1440×900`)
- **Link:** https://mobbin.com/
- **Why it's here:** Leading UI pattern library (public hero reachable; inner libraries login-gated).
- **Borrow (structural):** Inline brand/icon chips woven directly inside a large centered sans headline to add tactile personality while keeping the surrounding whitespace completely austere.

---

## 03 · `type/` — Editorial Scale, Serif + Sans + Mono Pairings (7 shots)

### 24. `type/anthropic-news.png` (`1440×900`)
- **Link:** https://www.anthropic.com/news
- **Why it's here:** Editorial newsroom grid that pairs warm literary serifs with small uppercase/mono metadata and organic nature-meets-science imagery.
- **Borrow (structural):** 3-column newspaper hierarchy: micro category + date eyebrow (`Announcements · Dec 21, 2026`) directly above hairline rules, dominant center feature card (`2×` width), flanked by stacked text-led briefs.

### 25. `type/anthropic-article.png` (`1440×900`)
- **Link:** https://www.anthropic.com/news/claude-3-5-sonnet
- **Why it's here:** Benchmark long-form reading layout for technical honesty, methodology notes, and evidence appendices.
- **Borrow (structural):** Three-zone editorial grid: numbered table-of-contents rail (`01`–`05`) on the left, comfortable `62ch` serif/sans reading column in the center, and key-value metadata table (`Published`, `Category`, `Topics`) on the right.

### 26. `type/anthropic-research-type.png` (`1440×900`)
- **Link:** https://www.anthropic.com/research
- **Why it's here:** Confident, un-cluttered statement typography over warm paper with a clean 4-column taxonomy bar.
- **Borrow (structural):** Oversized left-aligned thesis statement (`~56px`, tight `-0.02em` tracking) separated by a subtle 1px rule from four equal icon+title+2-line-blurb columns—ideal for Mycelium's four core traits (Split, Federate, Hibernate, Glass Box).

### 27. `type/apple-macbook-pro-type.png` (`1440×900`)
- **Link:** https://www.apple.com/macbook-pro/
- **Why it's here:** Textbook dark-mode typographic hierarchy for numbers, specs, and side-by-side comparisons without ugly HTML tables.
- **Borrow (structural):** Centered vertical comparison columns using extreme scale jumps (`3.0 lb.` / `24 hours` at ~32px bold paired with `11px` muted grey qualifiers) and tiny monochrome glyphs replacing verbose labels.

### 28. `type/linear-redesign-essay.png` (`1440×900`)
- **Link:** https://linear.app/now/how-we-redesigned-the-linear-ui
- **Why it's here:** Shows how to make long-form dark-mode reading feel calm and authoritative rather than tiring.
- **Borrow (structural):** Centered narrow editorial column (`~640px`), muted silver body ink (`~#9e9e9e` rather than harsh `#fff`) for paragraphs, high-contrast crisp white strictly reserved for the headline, and generous vertical rhythm around inline diagrams.

### 29. `type/stripe-sessions-type.png` (`1440×900`)
- **Link:** https://stripe.com/sessions
- **Why it's here:** Extreme scale contrast paired with minimalist event/deck typography.
- **Borrow (structural):** Massive tight-tracked left display headline (`-0.035em`, line-height `0.98`) balanced against tiny upper-right tabular metadata blocks (`May 4–6, 2027` / venue) in a clean asymmetric 75/25 top band.

### 30. `type/vercel-geist-font.png` (`1440×900`)
- **Link:** https://vercel.com/font
- **Why it's here:** Official specimen for **Geist** and **Geist Mono** — the exact UI and mono typefaces used in Mycelium's design system.
- **Borrow (structural):** Specimen-poster layout: monumental tight-tracked wordmark anchored bottom-left, tiny tabular weight/size ticks pinned to the right edge (`128 / 64 / 32 / 16`), and pill-toggle switcher centered top.

---

## 04 · `colour/` — Surface Restraint, Warm Paper vs Obsidian & Single-Accent Discipline (7 shots)

### 31. `colour/anthropic-company-warm.png` (`1440×900`)
- **Link:** https://www.anthropic.com/company
- **Why it's here:** Direct light-mode benchmark for Mycelium's bone paper (`#F5F2EA`) + ink ground.
- **Borrow (structural):** Warm off-white background (`~92%` of canvas), deep charcoal ink (never harsh `#000000`), solid charcoal primary pill, and hairline warm-grey rules — proving zero-gradient warmth reads as human and senior.

### 32. `colour/apple-iphone-pro-dark.png` (`1440×900`)
- **Link:** https://www.apple.com/iphone-18-pro/
- **Why it's here:** Masterclass in Mycelium's core rule: "at most one glowing thing per frame" on an obsidian canvas.
- **Borrow (structural):** 85% pure dark void surrounding one luminous metallic/warm focal centerpiece, with a single restrained accent CTA pill pinned cleanly in the bottom right dock.

### 33. `colour/linear-method-dark.png` (`1440×900`)
- **Link:** https://linear.app/method
- **Why it's here:** Exact visual twin to Mycelium's dark soil + Instrument Serif manifesto moments.
- **Borrow (structural):** Near-black ground with almost imperceptible top atmospheric falloff, crisp white display serif (`Practices for building`), tiny tracked uppercase eyebrow above, and muted grey subcopy—zero decorative colour anywhere.

### 34. `colour/raycast-teams-dark.png` (`1440×900`)
- **Link:** https://www.raycast.com/teams
- **Why it's here:** Demonstrates how to visualize a multi-node network/team orbiting a center on a dark canvas without falling into sci-fi neon clichés.
- **Borrow (structural):** Deep midnight ground with ultra-low-opacity concentric orbital rings, tiny crisp node avatars along the arcs, and a single warm-amber eyebrow pill acting as the sole chromatic spark.

### 35. `colour/stripe-connect-light.png` (`1440×900`)
- **Link:** https://stripe.com/connect
- **Why it's here:** Light-mode flow diagram discipline directly applicable to Mycelium's multi-outlet / payout routing graphics.
- **Borrow (structural):** Pure white canvas where colour is reserved exclusively for semantic flow lines and participant pills (`Customer`, `Merchant`, `Platform`), keeping connector geometry razor-thin and legible.

### 36. `colour/stripe-radar-dark.png` (`1440×900`)
- **Link:** https://stripe.com/radar
- **Why it's here:** High-contrast dark-ground / bright-card inversion for risk, guardrails, and approval gates (Mycelium's saffron human-gate & chili red-line states).
- **Borrow (structural):** Subtle dark architectural dot/line grid behind a single stark white inspection card flanked by dark checklist pills (`Validate business name`, `Assess risk level`, `Risk score 0/100`) — immediate figure-ground clarity for "shows its working".

### 37. `colour/vercel-ai-monochrome.png` (`1440×900`)
- **Link:** https://vercel.com/ai
- **Why it's here:** Proof that AI agent positioning looks sharpest when stripped of rainbow gradients entirely.
- **Borrow (structural):** Strict achromatic palette (paper white + `#111` ink + 1px hairline grey frame) so that whenever a semantic status colour (spore lime, saffron, chili, mist) enters the frame, it carries 100% signal.

---

## 05 · `motion-stills/` — Launch Film Thumbnails & Framing (8 shots)

*Per brief: YouTube launch films are linked directly and captured as official `1280×720` thumbnails only.*

### 38. `motion-stills/yt-apple-event.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=ZiP1l7jlIIA
- **Why it's here:** Apple flagship keynote opener (*Wonderlust*) — pure dark-stage particle/organic dissolution around a central mark.
- **Borrow (structural):** Centered iconic silhouette dissolving into fine organic grain on pitch black + a single 1-word title centered underneath with generous vertical margin (direct template for Mycelium's spore-to-`m` resolve card).

### 39. `motion-stills/yt-samsung-first-look.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=4LTI-rGQ5cU
- **Why it's here:** Samsung hardware teaser framing (*The First Look 2027*) — theatrical spotlight staging on dark void.
- **Borrow (structural):** Single volumetric top light cone illuminating a dark stage floor with one crisp centered sans sentence (`The next era of TV begins`) — maximum drama with zero visual clutter.

### 40. `motion-stills/yt-anthropic-claude-code.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=AJpK3YTTKZ4
- **Why it's here:** Anthropic's *Introducing Claude Code* launch film — human builders on camera paired with editorial serif title cards and a tiny quirky mascot pixel-bot in the corner.
- **Borrow (structural):** Warm natural office frame with massive white editorial serif text split top-left (`Introducing`) and bottom-right (`Claude Code`) layered *behind/around* the founders' heads + one tiny playful brand mascot pinned bottom-left. Directly informs Minhaj-on-camera slots!

### 41. `motion-stills/yt-linear-new-linear.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=cqUgMrqNsog
- **Why it's here:** *Introducing the new Linear* — extreme macro UI crop that treats software chrome like industrial hardware.
- **Borrow (structural):** Tight macro crop on just 20% of the interface (a beveled dark rail with four crisp icons emerging out of pure black) — directly reinforces Mycelium's video rule: never show raw full-screen UI for >3 s; crop tightly to the single detail that matters.

### 42. `motion-stills/yt-linear-asks.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=jZvZfBl3VOw
- **Why it's here:** *Linear Asks* micro-launch — crisp kinetic title-card discipline for short LinkedIn/social product spots.
- **Borrow (structural):** Tracked uppercase coloured eyebrow (`LINEAR ASKS`) directly over a bold two-line contrast statement (`Turn Slack requests` in bright white / `into actionable issues` in muted grey) resting over a restrained dark geometric texture.

### 43. `motion-stills/yt-arc-launch.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=n5Vwrj1gEWs
- **Why it's here:** The Browser Company's *Arc 1.0 | Everything or nothing* — deadpan vintage weirdness paired with crisp modern minimalism.
- **Borrow (structural):** High-contrast monochrome archival-humor image + clean corner-pinned brand mark (top-left) and version stamp (`v1.0` top-right). Perfect structural blueprint for Mycelium's "unhinged idea, polished execution" thumbnail energy.

### 44. `motion-stills/yt-raycast-focus.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=ykaj0pS4A1A
- **Why it's here:** *Raycast Focus: Enter Flow State* — cinema-grade human close-up with zero text overlay, proving B2B software films can look like real cinema.
- **Borrow (structural):** Text-free macro human portrait with shallow depth of field and moody warm-vs-cool practical lighting — stops a muted LinkedIn feed scroll faster than any feature-list thumbnail.

### 45. `motion-stills/yt-stripe-sessions.png` (`1280×720`)
- **Link:** https://www.youtube.com/watch?v=lIsHZfRl2zw
- **Why it's here:** *Stripe Sessions 2026 | Keynote* — clean B2B executive keynote thumbnail without YouTube clickbait clutter.
- **Borrow (structural):** Asymmetric light-surface editorial split: crisp sans title + 2-line thesis + bottom-left wordmark on warm off-white left (`48%`), paired with an angled geometric cutout portrait on deep brand blue right (`52%`).
