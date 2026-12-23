# Mycelium glass-box UI: system spec (v2, "Underground")

This spec covers the product UI in `ui/` (Vite + React 18, plain CSS in `ui/src/styles.css`). It is written for
the implementer. The file-by-file change list is in [`ui-inventory.md`](ui-inventory.md).

**Status.** These are the recommended picks: Mona Sans + Monaspace Neon, the Underground palette and logo B
"Thread". Minhaj's choice is still open, so **every font and colour comes from [`tokens.css`](tokens.css)**. A different
pick changes `tokens.css` (and the mark component), not the components.

**Targets:**

| File | What it shows |
|---|---|
| `brand/v2/ui-mock.png` | Decisions tab, dark |
| `ui-mock-light.png` | Same markup with `data-theme="light"` |
| `ui-mock-org.png` | Org tab after a split |
| `ui-mock-detail.png` | Ledger with the detail drawer |

All four come from the same tokens, built by `brand/v2/mock.py`. When this spec and the mock disagree, this spec wins.

**Bar:** Linear, Vercel, Stripe. Quiet chrome, dense tables, one accent, numbers do the talking. The product is a
fungus, but the UI is an instrument: **no hand-drawn style, no illustrations, no emoji, and no mushrooms in product UI.**

---

## 0. The ten rules

1. **One typeface and its mono.** Mona Sans for UI text, Monaspace Neon for data (ids, capabilities, times,
   amounts in tables, code). Nothing else.
2. **One accent (foxfire).** It means *live / acting / selected / focus*. It is never decoration, never a button fill and never a large area.
3. **Status is a 6 px dot and/or coloured text. Never a filled or tinted pill.** There are four signals:

   | Signal | Means | Token |
   |---|---|---|
   | accent | acted / executed / live | `--color-accent` |
   | wait | a human decides | `--color-wait` |
   | redline | blocked / denied / error / human-only | `--color-redline` |
   | memory | evidence / memory / structural change | `--color-memory` |

   Plus `--color-idle` (grey) for shadow, suggest-only and hibernating.
4. **Primary buttons are bone on dark (ink on light).** They are not green.
5. **1 px borders at low alpha.** Use `--color-border-subtle` inside a panel and `--color-border` on panel edges.
6. **Radius:** 6 px for controls, 8 px for panels and overlays. Nothing else, including on pills.
7. **No gradients, no glows, no tinted backgrounds for meaning.** There is one shadow, `--shadow-overlay`, used
   only on drawers, modals, popovers and toasts.
8. **Sentence case everywhere.** The only uppercase is the 11 px mono *eyebrow label* (§2), at most one per block.
9. **Synthetic data is always labelled.** The header tag `SYNTHETIC DATA` is permanent while `company.synthetic`.
10. **No invented numbers.** Every figure on screen comes from the API. Where a value is unknown, render `—` in `--color-text-faint`.

---

## 1. Typeface

| Role | Family | Token | Notes |
|---|---|---|---|
| UI text | **Mona Sans** (variable, wdth 75–125, wght 200–900) | `--font-sans` | `font-stretch: 100%` for text. `--font-stretch-display` (112%) only on display numbers and the drawer headline. |
| Data | **Monaspace Neon** (variable, wght 200–800) | `--font-mono` | ids, capability names, times, table amounts, JSON/drafts, eyebrow labels. |

- Files: `brand/v2/fonts/MonaSans-VF.woff2` and `MonaspaceNeon-VF.woff2`. These are subset to Latin-1, punctuation, arrows, ₹, ✓ and ✗.
  Copy them to `ui/public/fonts/` with both OFL texts. Mona Sans and Monaspace are © GitHub, OFL 1.1, and "Monaspace" is a Reserved Font Name. The subset keeps its name, which is allowed because it is unmodified apart from subsetting for web delivery. Credit both in `CREDITS-brand.md`.
- Numbers: every element showing numbers that change or line up gets `font-variant-numeric: tabular-nums`.
- Mona Sans renders well at 13–15 px. Don't go below 12 px for sans text. Mono can go to 11 px for eyebrows only.
- Rupees: `₹2,641`, `₹686.00`. Use Indian grouping where the backend gives INR (`20,00,000`). Keep `fmtInr` in
  `format.ts`, which already does this.

## 2. Type scale

Shorthands live in `tokens.css` as `font: var(--text-*)` with a matching `letter-spacing: var(--tracking-*)`.

| Token | Size / line | Weight | Tracking | Family | Use |
|---|---|---|---|---|---|
| `--text-display` | 32 / 40 | 600 | −0.02em | sans, stretch 112% | Drawer headline amount (`₹686.00`), KPI on wide screens |
| — KPI value | 24 / 32 | 600 | −0.02em | sans | KPI strip numbers (`139 / 139`). The denominator is 15 px `--color-text-secondary`. |
| `--text-title` | 20 / 28 | 600 | −0.01em | sans | Modal title, empty-state title |
| `--text-heading` | 15 / 22 | 600 | −0.005em | sans | Panel title in the panel header |
| `--text-body` | 14 / 20 | 400 (500 for names) | 0 | sans | Default UI text, table cells |
| `--text-small` | 13 / 18 | 400 | 0 | sans | Secondary lines, buttons (500), tabs (500) |
| `--text-caption` | 12 / 16 | 400 | +0.005em | sans | Sublines under a cell name, foot notes, legend |
| `--text-mono` | 13 / 20 | 400 | 0 | mono | Capability names, ids, table times and amounts |
| `--text-mono-small` | 12 / 16 | 400 | 0 | mono | Axis ticks, partition ids, evidence source lines |
| `--text-label` | 11 / 16 | 500 | +0.06em, UPPERCASE | mono | Eyebrows: `SHORT PAYOUTS FOUND`, `EVIDENCE · 3`, the `SYNTHETIC DATA` tag |

Body is `font: var(--text-body); color: var(--color-text);` with `-webkit-font-smoothing: antialiased`.
Weights in use: 400, 500 and 600. **Never 700+** in product UI.

## 3. Space and layout

**4 px grid.** All padding, margins and gaps come from `--space-*`: 4, 8, 12, 16, 20, 24, 32, 40, 48, 64.

| Thing | Value |
|---|---|
| Page max width | `--layout-max` 1440 px, centred. The header and tab bar run full-bleed, with content inside at max width. |
| Columns | 12 columns, gutter `--layout-gutter` 16 px, page margin `--layout-margin` 20 px (12 px under 640). |
| Main + side | Main = columns 1–8, side = columns 9–12, which is about 420 px at 1440. Below 1100 px, side stacks under main. |
| Vertical rhythm | 16 px between panels. 24 px above a section that starts a new topic. |
| Header bar | 48 px, `--color-panel`, bottom border `--color-border`. |
| Tab bar | 44 px, page background, bottom border `--color-border`. |

### Panel anatomy (`.card`)

```
┌───────────────────────────────────────────────────────────┐  bg --color-panel · 1px --color-border · radius 8
│ Title  subline                         legend / actions   │  head: 44px · padding 0 16px · border-bottom subtle
├───────────────────────────────────────────────────────────┤
│ body: padding 16px (tables: 0, rows carry their own 16px) │
├───────────────────────────────────────────────────────────┤
│ foot: 12px caption, secondary · optional                  │  48px · border-top subtle · padding 0 16px
└───────────────────────────────────────────────────────────┘
```

- Title: `--text-heading`, `--color-text`. Subline: `--text-small`, `--color-text-secondary`, 8 px after the title, on the same baseline.
- Right slot: legend (dot + caption), a ghost button, or underline filter tabs. **Never pills.**
- Panels don't nest. Inside a panel, group with dividers (`--color-border-subtle`) and spacing, not inner boxes.
  Exception: the KPI strip is one panel split into 4 cells by vertical dividers.

## 4. Colour

### Neutrals (9 steps, warm olive "loam")

| Step | Hex | Semantic token (dark) | Use |
|---|---|---|---|
| loam-0 | `#0d0c0a` | `--color-bg` | Page |
| loam-1 | `#141310` | `--color-panel`, `--color-overlay-bg` | Panels, header, drawers |
| loam-2 | `#1b1a16` | `--color-raised` | Row hover, input bg, segmented track |
| loam-3 | `#25231e` | `--color-selected` | Selected row, pressed |
| loam-4 | `#34312a` | (strong rules / tracks) | Chart tracks, slider rail |
| loam-5 | `#57534a` | `--color-text-faint`, `--color-idle` | Disabled, `—`, axis ticks, idle dot |
| loam-6 | `#8a8478` | `--color-text-secondary` | Labels, column heads, meta (5.0:1 on panel) |
| loam-7 | `#bdb7aa` | `--color-text-body` | Paragraphs (9.3:1) |
| loam-8 | `#ece7dc` | `--color-text`, `--color-primary-bg` | Primary text and numbers (15:1). Primary button fill. |

Borders are hypha (loam-8) at alpha: subtle 6%, default 10%, strong 18%. Alpha borders sit correctly on
any of the surfaces above, which solid greys don't.

### Accent and signals

| Token | Dark | Light | Contrast on panel (dark / light) | Means |
|---|---|---|---|---|
| `--color-accent` | foxfire `#8ef0a7` | `#157a43` | 13.4 / 5.1 | Acted, executed, live, selected tab underline, focus ring, the series that matters |
| `--color-wait` | chanterelle `#f2ae4b` | `#9c5a08` | 9.7 / 5.1 | Waiting on a human, require-approval |
| `--color-redline` | agaric `#f0634b` | `#c3371f` | 5.8 / 5.1 | Red line hit, human-only, denied, rejected, error, offline |
| `--color-memory` | blewit `#b4a4f2` | `#6a4fc4` | 8.4 / 5.6 | Memory read/written, evidence, split/federate/merge, replay |
| `--color-idle` | loam-5 | ink-5 | (dot only) | Shadow, suggest-only, hibernating, retired |

All text pairs pass WCAG AA (4.5:1) in both themes. Faint text (2.4:1) is only for disabled states and `—`.

**Poster colours** (rust, ochre, lichen) are brand/marketing only. They do not exist in `tokens.css` and never appear in product UI.

### Light theme ("spore print")

Set `data-theme="light"` on `<html>`. Same semantic names, with paper/ink primitives. Dark is the default, and the
pitch demo runs dark. Light exists for print, docs screenshots and daylight projectors.

### Status mapping (replaces `STATUS_TONE`, `VERDICT_TONE` in `ui.tsx`)

| Value | Dot | Text |
|---|---|---|
| `executed`, `approved`, `auto`, `active`, `allow` | accent | "Executed", "Approved", "Auto", "Active", "Allowed" |
| `pending`, `proposed`, `require_approval` | wait | "Waiting on owner", "Proposed", "Needs approval" |
| `rejected`, `denied`, `deny` | redline | "Rejected", "Denied", "Blocked" (or "Human only" when a human-touch line matched) |
| `hibernating`, `merged`, `retired`, shadow | idle | as is, sentence case |
| memory / evolution | memory | "Memory written", "Applied · reversible", "Split" |

Residency (`IN` / `UAE` / `GLOBAL`) is mono-small text in `--color-text-secondary`, e.g. `UAE · karama`. It is not a coloured
chip. On the org graph, a UAE partition is shown by a dashed `--color-border-strong` box labelled `UAE RESIDENCY`.

## 5. Shape, elevation, motion

- Radius: `--radius-sm` 6 px for buttons, inputs, segmented controls, tags and kbd. `--radius-md` 8 px for panels, drawers, modals and toasts.
  Dots are circles. There are no other radii, and no 999 px pills anywhere.
- Elevation: flat. Surfaces separate by background step and border. `--shadow-overlay` is only for drawer, modal, popover and toast.
- Scrim behind a drawer or modal: `--color-scrim`. No blur.
- Motion: `--dur-fast` 120 ms for hover and colour, `--dur` 200 ms with `--ease` for drawer slide (translateX 16 px + fade) and
  modal fade. No bounce and no shimmer. `prefers-reduced-motion` turns all motion off.
- Focus: `:focus-visible { outline: none; box-shadow: var(--focus-ring); }` on every interactive element.

## 6. Components

The class names below are the ones already in `ui/src`, so most changes are CSS only. See the inventory.

### 6.1 Buttons (`.btn`)

| Variant | Class | Spec |
|---|---|---|
| Primary | `.btn.btn-primary` | bg `--color-primary-bg`, text `--color-primary-fg`, no border. Hover `--color-primary-hover`. One per view region. |
| Secondary | `.btn` (default) | transparent, 1 px `--color-border-strong`, text `--color-text`. Hover bg `--color-raised`. |
| Ghost | `.btn.btn-ghost` | transparent, no border, text `--color-text-secondary`. Hover text `--color-text`, bg `--color-raised`. |
| Danger | `.btn.btn-danger` | Same as secondary, but text `--color-redline`. **Never a red fill.** Destructive confirm in a dialog uses it too. |

- Size: height `--h-control` 32 px, padding 0 12 px, `--text-small` 500, radius 6, gap 6 px for an icon.
- `.btn-sm` is 24 px high, padding 0 8 px, 12 px text.
- Disabled: opacity .4, no hover. Busy: keep the width and replace the label with "Working…". No spinner glyphs.
- Icons are 16 px, 1.5 px stroke, `currentColor`. Use text glyphs only for `→` and `·`. **Remove "▶" and "◉".**

### 6.2 Tabs (underline)

- Page tabs (tab bar) and in-panel filters (replacing `.pill`) are the same component.
- Items: `--text-small` 500, `--color-text-secondary`, 24 px gap (16 px in a panel header), height = bar height.
- Active: `--color-text`, plus `box-shadow: inset 0 -2px 0 var(--color-accent)`. Hover: `--color-text`.
- Filter counts are mono-small, secondary, 4 px after the label: `Waiting 3`.
- Markup: `role="tablist"` / `role="tab"` / `aria-selected`.

### 6.3 Badge (text + dot), replacing `.chip`

```css
.chip { display:inline-flex; align-items:center; gap:8px; font: var(--text-small); color: var(--color-text);
        background:none; border:0; padding:0; border-radius:0; white-space:nowrap; }
.chip::before { content:""; width:var(--dot); height:var(--dot); border-radius:50%; background:var(--dot-c, var(--color-idle)); flex:none; }
.chip-green, .chip-teal   { --dot-c: var(--color-accent); }
.chip-amber, .chip-orange { --dot-c: var(--color-wait); }
.chip-red                 { --dot-c: var(--color-redline); color: var(--color-redline); }
.chip-violet, .chip-blue  { --dot-c: var(--color-memory); }
.chip-neutral             { --dot-c: var(--color-idle); color: var(--color-text-secondary); }
```

- Redline text is coloured. The other badges keep `--color-text` and only the dot carries the hue.
- **Tag** (for labels that aren't status: `SYNTHETIC DATA`, `split.v1`, residency) uses `.tag`: `--text-label`, 1 px
  `--color-border-strong`, radius 6, height 20 px, padding 0 6 px, `--color-text-secondary`. There is one in the header and at most one per panel head.

### 6.4 Tables (`.tbl`)

- `width:100%; border-collapse:collapse`.
- Head row: 36 px. `th` is `--text-small` 400, `--color-text-secondary`, left aligned (numeric columns right), **sentence case, no uppercase**,
  bottom 1 px `--color-border-subtle`.
- Body rows: `--h-row` 40 px (`.tbl-sm` is 32 px). `td` padding 0 16 px (the first and last cells are 16 px from the panel edge). Divider is 1 px `--color-border-subtle`.
- Cell types:
  - name: body 500
  - meta: secondary
  - capability, time, id, amount: `--text-mono`
  - amount: right aligned, tabular, text colour
  - empty: `—` faint
- Hover: bg `--color-raised`.
- Selected `.row.sel`: bg `--color-selected` + `box-shadow: inset 2px 0 0 var(--color-accent)`.
- Future rows in replay (`.future`): opacity .35.
- Inline row actions (pending decisions only): `.btn-sm` primary "Approve" + `.btn-sm.btn-ghost` "Reject", right aligned in the last column.
- Mobile (<640): rows become 2-line blocks (name + amount on line 1, status + meta on line 2). Keep the current `data-l` / `.c-*` grid approach, restyled.

### 6.5 Autonomy dial (`.dial` / `.dial-opt`)

A segmented control: SUGGEST · APPROVE · AUTO.

```
┌─────────┬─────────┬──────┐
│ SUGGEST │ APPROVE │ AUTO │   height 24 · radius 6 · 1px --color-border · track --color-panel
└─────────┴─────────┴──────┘   labels: --text-label (mono 11/500, +.06em), --color-text-faint
                                active segment: bg --color-primary-bg, text --color-primary-fg
```

- One active segment. Its fill is bone, not a per-level colour. **Remove `on-0/1/2` hues.**
- Dividers between segments: 1 px `--color-border`.
- Interactive (org / autonomy panel): hover on an inactive segment turns its text to `--color-text`. Click opens the existing
  `ReasonDialog` "Set dial".
- Read-only (ledger column, drawer): same look, `pointer-events:none`.
- **Locked (human-only):** a human-touch line forbids autonomy for this capability. Border dashed `--color-border-strong`, **no
  segment active**, all labels faint. The line text appears next to it in `--color-redline`: in the autonomy row subline ("Udhaar ·
  human only for family") and as the ledger status ("Human only"). Never light a level on a locked dial.
- Recent drop ("two rejections drop a step"): a caption under the row, `↓ APPROVE → SUGGEST · 2 rejections`, in `--color-wait`.
- Accessibility: `role="radiogroup"`, each segment is `role="radio"` with `aria-checked`. Locked uses `aria-disabled="true"` plus `title` = the line text.

### 6.6 Charts

- Lines are 1.5 px, `--color-chart-1` for the series that matters and `--color-chart-2` for baseline/comparison. **No area fills, no gradients.**
- Gridlines are 1 px `--color-chart-grid`, horizontal only. Axis ticks are `--text-mono-small` faint. No axis lines.
- Points: 6 px dots only where they carry meaning (an event). Thresholds: 1 px dashed `--color-text-faint`, labelled at the right end in
  mono-small ("bar 60%").
- Ranges (forecast p10–p90): a 1 px outline box `--color-border-strong` on a 4 px rail `--loam-4`/`--color-raised`, the p50 tick is 2 px `--color-text`, and the
  chosen prep tick is 2 px `--color-accent`. The cap is a dashed redline tick. No tinted band.
- Win-rate bars (router, scoreboard): a 4 px rail (`--color-raised`) with fill `--color-text-secondary` and a 1 px dashed threshold. The fill is accent
  only when it is above the promotion bar.
- Timeline lanes (Decisions tab): one lane per partition group, 1 px gridline, a 6 px dot per event in its signal colour, and a 1 px
  vertical `--color-text-secondary` "now" line. Hover a dot for a tooltip (overlay style). Click selects the decision.
- Use SVG with `vector-effect: non-scaling-stroke`. Values come from the API, and charts are hidden (not faked) when data is missing.

### 6.7 Inputs

- Text and select: 32 px, bg `--color-raised`, 1 px `--color-border`, radius 6, padding 0 10 px, `--text-body`. Hover border is strong, focus is the ring.
- Label above: `--text-caption` secondary, 6 px gap.
- Slider: 2 px rail `--loam-4`, 12 px thumb `--color-text` (no shadow), value in mono to the right.
- Toggle: replace the switch with a 2-option segmented control (same as the dial), labels "Off" / "On".
- Textarea (reason dialog): same as a text input, min-height 96 px, mono when it holds a draft.

### 6.8 Overlays

- **Drawer** (`.panel`, the detail and evolution panels): right side, `--drawer-w` 560 px (`--drawer-w-wide` 680 for evolution). Full height
  below the header, bg `--color-overlay-bg`, left border `--color-border`, `--shadow-overlay`, radius 0.
  - Head: 44 px, with a dot + title + mono capability and a ghost "Close" (Esc).
  - Body: padding 20 px.
  - Sticky foot: 64 px, holding the actions. The primary action comes first ("Approve and send"), then secondary ("Edit draft"), ghost ("Reject"), and on the far right ghost "Export why".
- **Modal** (`.modal`): centred, 480 px (`.modal-wide` 720), radius 8, `--shadow-overlay`, padding 24 px, `--text-title` heading.
- **Toast**: bottom-right, 360 px, radius 8, overlay bg + shadow, dot + text, auto-dismiss 5 s.
- **Tooltip**: `--color-overlay-bg`, 1 px border, radius 6, padding 6 px 8 px, `--text-caption`, no arrow.

### 6.9 KPI strip

- One panel with 4 equal cells divided by 1 px `--color-border-subtle`. Each cell has padding 16 px and contains:
  - an eyebrow `--text-label` secondary
  - the value (24/32, 600, −0.02em, tabular)
  - a caption that says where the number comes from and its honesty qualifier ("synthetic, 12 wks", "no saving claimed")
- Only render a tile whose value comes from the API (see the inventory for sources). A missing source means the tile is omitted, not zeroed.

### 6.10 Empty, loading, error

- Empty: a caption in the panel body. One line of secondary text, plus one ghost action if there is a next step ("Load synthetic week").
- Loading: keep the layout, render rows at final height with `—` in faint text. **No shimmer gradient.**
- Error / offline banner: a 40 px strip under the tab bar with bg `--color-panel`, a bottom border, a redline dot + text, and a ghost "Retry".

### 6.11 Logo in the header

The mark is 20 px, `currentColor` (`--color-text`). The spore circle is `--color-accent`. It is followed by the wordmark text "mycelium" in Mona Sans, 15 px, 600,
−0.01em. A 1 px × 16 px divider follows, then the company name (14 px, 500) and the outlet summary (13 px, secondary). The mark lives in one
component (`Mark.tsx`) so the final logo pick is a single-file swap. The favicon uses the same path.

## 7. Content style

- Sentence case. Verbs on buttons ("Approve and send", "Run weekly reconciliation").
- Name the actor: "Payout Reconciler drafted a claim", not "Claim drafted".
- Honesty words are part of the UI: "drafted", "simulated outbox", "shadow", "synthetic", "estimated". Never "recovered",
  "saved" or "AI-powered".
- Times are mono `HH:MM` in sim time. Dates are `22 Dec`.
- Separators: ` · ` (middle dot with spaces). Arrows for change: `8 → 10`.

## 8. Page layout: main dashboard

```
┌ header 48 ─────────────────────────────────────────────────────────────────────────────────────────┐
│ [mark] mycelium │ Dum & Co. Biryani  5 outlets · Hyderabad 4, Dubai 1     sim 22 Dec 23:53 IST · ● running  cost $— ▾  [SYNTHETIC DATA] │
├ tabs 44 ───────────────────────────────────────────────────────────────────────────────────────────┤
│ Decisions  Org  Memory  Forecast  Council                 Replay  Load synthetic week  [Run the story] [Run weekly reconciliation] │
├ (replay strip 40, only while replaying) ───────────────────────────────────────────────────────────┤
│ max 1440, margin 20, gap 16                                                                        │
│ ┌ KPI strip (12 col) ───────────────────────────────────────────────────────────────────────────┐ │
│ ├ Timeline (12 col): lanes Payouts / Kitchen / Customer / Owner, 24h axis, now line ─────────────┤ │
│ ├ Ledger (8 col) ─────────────────────────────────────┐ ┌ Autonomy (4 col) ──────────────────────┐ │
│ │ Time · Capability · Cell · Subject · Amount · Dial · Status · (actions)│ │ capability rows + dial · human-touch note │ │
│ └─────────────────────────────────────────────────────┘ └ foot: [Review N waiting] History ──────┘ │
└────────────────────────────────────────────────────────────────────────────────────────────────────┘
Detail drawer (560) slides over the right side when a ledger row is selected. The ledger stays visible and the row stays selected.
```

| Tab | Content |
|---|---|
| **Decisions** | KPI strip, Timeline, Ledger (8) + Autonomy (4). Target: `ui-mock.png`. |
| **Org** | Org graph (8) + side (4): the selected evolution record (split checks, before → after), or the selected cell's capabilities and dials. The evolution strip from the timeline lives here as a list. Target: `ui-mock-org.png`. |
| **Memory** | Memory traces graph (8) + stats and recent cross-cell reads (4). |
| **Forecast** | Prediction (Forecast card) and Router on the top row (6 + 6), then Referee scoreboard (12), then What-if (12). |
| **Council** | Council sessions (8) + convene form (4). |

- The tab is kept in the URL (`?tab=org`) so links and the story replay can deep-link. The default is Decisions. `?replay=` keeps working on any tab.
- Story run ("Run the story") switches tabs as the steps run, if the step names a surface. Otherwise it stays on Decisions.
- Responsive: under 1100 px, side columns stack under main. Under 640 px, tabs scroll horizontally, header actions collapse into a
  "⋯" menu (ghost), and the drawer becomes full-width.

## 9. Implementation notes

- Import order: `tokens.css` first (copied to `ui/src/tokens.css`, with font URLs pointing at `/fonts/…` via Vite `public/`),
  then `styles.css`. `styles.css` must not contain a single hex value or font name when done. Check with:
  `grep -nE "#[0-9a-fA-F]{3,8}\b|rgba?\(|Inter|system-ui" ui/src/styles.css` should print nothing (except inside comments).
- `tokens.css` §8 has legacy aliases (`--bg`, `--card`, `--line`, `--fg`, `--dim`, `--accent`, `--green`, …) so the old stylesheet
  renders in the new palette from the first commit. Migrate rules to semantic tokens, then delete the aliases.
- Base reset in `styles.css`: `*{box-sizing:border-box;margin:0}`, `body{background:var(--color-bg); color:var(--color-text);
  font:var(--text-body); -webkit-font-smoothing:antialiased; text-rendering:geometricPrecision}`.
- Swapping a pick later: a typeface change edits `--font-sans`, `--font-mono`, the `@font-face` blocks and possibly `--text-*` sizes.
  An accent change edits `--foxfire`/`--foxfire-ink`. A logo change edits `Mark.tsx` and the favicon. No component changes.
- Verify by rendering the app with the backend's synthetic week loaded at 1440×900 and comparing it against `ui-mock.png`.
  Check: no pill shapes, no gradient, no green button, one accent colour on screen, all text in Mona Sans or Monaspace.
