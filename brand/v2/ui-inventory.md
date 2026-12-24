# UI redesign: component inventory, file by file

This is for the implementer moving `ui/` to the v2 system. The rules live in [`ui-spec.md`](ui-spec.md) (cited as §n
below), the tokens in [`tokens.css`](tokens.css), and the target images in `ui-mock*.png`.

**Effort key:**
- **CSS** = styles only, no JSX change
- **S** = small JSX change (classes, markup order)
- **M** = layout or structure change
- **New** = new file

**Order of work** (each step leaves the app working, so commit after each):

1. Fonts + tokens + aliases. The app is already in the new palette after this step.
2. `styles.css` primitives: base, buttons, chips, tables, panels, tabs/filters, dial.
3. `ui.tsx` + `Mark.tsx`.
4. `App.tsx`: header, tab bar, tab routing.
5. Ledger + Timeline + Autonomy (the Decisions tab).
6. Drawers (DetailPanel, EvolutionPanel).
7. Org, Memory, Forecast, Router, Scoreboard, What-if, Council, Replay.
8. Delete the legacy aliases and run the grep check (§9).

Do not change `api.ts`, `types.ts`, `usePoll.ts`, `replay.ts` or backend contracts. This redesign is presentation only.

---

## 0. Setup (step 1)

| File | Change | Effort |
|---|---|---|
| `ui/public/fonts/` | **New.** Copy `brand/v2/fonts/MonaSans-VF.woff2`, `MonaspaceNeon-VF.woff2`, `OFL-MonaSans.txt`, `OFL-Monaspace.txt`. | New |
| `ui/src/tokens.css` | **New.** Copy `brand/v2/tokens.css` and change the two `src: url("fonts/…")` lines to `url("/fonts/…")`. Keep it byte-identical otherwise, so later picks can be diffed against brand/v2. | New |
| `ui/src/main.tsx` | Add `import "./tokens.css";` **before** `import "./styles.css";`. | S |
| `ui/index.html` | Change `meta color-scheme` from `dark` to `dark light`. Replace the favicon data-URI (green circle) with `/favicon.svg`. Add `<link rel="preload" href="/fonts/MonaSans-VF.woff2" as="font" type="font/woff2" crossorigin>`. | S |
| `ui/public/favicon.svg` | **New.** The Thread mark: the path from `Mark.tsx` on a 24×24 viewBox, stroke `#ece7dc`, spore `#8ef0a7`. It becomes the final export when Minhaj picks. | New |
| `ui/src/styles.css` `:root` | **Delete the whole `:root` block** (old `--bg … --mono`). `tokens.css` §8 aliases now supply those names. Replace the `body` font stack with `font: var(--text-body)` (§9 base reset). | CSS |

## 1. Shared primitives

### `ui/src/styles.css` (436 lines): rewrite section by section

| Old rule(s) | New | Ref |
|---|---|---|
| `body` system/Inter stack 14px | `font: var(--text-body); background: var(--color-bg); color: var(--color-text)` + antialiasing | §2, §9 |
| `h2, h3, th` uppercase + letter-spacing | Sentence case. `h2` → `--text-heading`; `th` → `--text-small` secondary. Remove `text-transform` and `letter-spacing` everywhere except `.eyebrow`/`.tag`. | §2, §6.4 |
| `.card`, `.card-h`, `.card-r`, radius 10 | Panel anatomy: radius 8, 1 px `--color-border`, head 44 px with a subtle bottom border, body padding 16 (0 when the body is a table). | §3 |
| `.app` max-width 1480, `.grid 1fr 420px` | `.app` full-bleed. Add `.page { max-width: var(--layout-max); margin: 0 auto; padding: var(--space-4) var(--layout-margin); }`. `.grid` = `grid-template-columns: minmax(0,1fr) var(--layout-side); gap: var(--layout-gutter)`. Add `.grid-6-6` and `.stack` helpers. | §3, §8 |
| `.btn`, `.btn-primary` (green fill), `.btn-danger` (red fill), `.btn-sm`, `.btn-story` | §6.1 exactly. Primary = bone. Danger = red text only. **Delete `.btn-story`** (it becomes a secondary `.btn`). Add `.btn-ghost`. | §6.1 |
| `.link` (blue underline) | `color: var(--color-text); text-decoration: underline; text-decoration-color: var(--color-border-strong); text-underline-offset: 3px`. Hover: decoration `--color-text`. | — |
| `.chip`, `.chip-*`, `.chip-synthetic`, `.chip-btn` | §6.3 CSS block (dot via `::before`, no background, no radius). `.chip-synthetic` → same as `.tag`. `.chip-btn` = chip + `cursor:pointer` + underline on hover. | §6.3 |
| `.pill`, `.pill.on`, `.filters` | Underline filter tabs: `.filters { display:flex; gap:16px; height:100% }`, `.pill { background:none; border:0; border-radius:0; padding:0; color:secondary; font: 500 13px/… }`, `.pill.on { color:text; box-shadow: inset 0 -2px 0 var(--color-accent) }`. The JSX keeps the `pill` class name. | §6.2 |
| `.tbl`, `.tbl-sm`, `.row`, `.row.sel` (inset accent bar), `.future`, `.table-wrap` | §6.4: 36 px head, 40/32 px rows, subtle dividers, `.row.sel` = selected bg + inset 2 px accent. | §6.4 |
| `.tbl-ledger` mobile grid (`.c-type/.c-amt/.c-cell/.c-status/.c-policy/.c-act`) | Keep the grid mechanics. Restyle the fonts and colours only. Remove the `.c-policy` column on desktop (see Ledger). | §6.4 |
| `.dial`, `.dial-opt`, `.dial-opt.on-0/1/2` (blue/amber/green fills) | §6.5 segmented. One `.dial-opt.on` style (bone fill), and **delete the `on-0/1/2` hue rules**. Add `.dial.lock` (dashed, nothing lit) and `.dial.ro` (`pointer-events:none`). | §6.5 |
| `.sk-line` (gradient shimmer), `.skeleton` | No shimmer. A static row at final height, `—` in faint text. | §6.10 |
| `.banner` (red fill) | §6.10 strip: panel bg, redline dot + text. | §6.10 |
| `.toast` (box-shadow 0 6px 24px) | §6.8 toast with `--shadow-overlay`. | §6.8 |
| `.scrim`, `.panel` (640 px, radius), `.panel-h`, `.panel-b`, `.panel-actions` | §6.8 drawer: 560 px, radius 0, left border, overlay shadow, 44 px head, sticky 64 px foot. Slide anim 200 ms, 16 px. | §6.8 |
| `.modal`, `.modal-bg`, `.modal-wide` (radius 12) | §6.8 modal: radius 8, 480/720, padding 24. | §6.8 |
| `.kv` (grid of boxed cells) | Unboxed: `grid-template-columns: 132px 1fr; row-gap: 12px`. Key secondary, value text. No borders. | ui-mock-detail |
| `.draft`, `.preview` (mono boxes) | `background: var(--color-raised); border: 1px solid var(--color-border-subtle); radius 6; padding 12px 16px; font: var(--text-mono); color: var(--color-text-body)`. | — |
| `.top`, `.brand`, `.logo`, `.top-mid`, `.simtime`, `.meter*`, `.top-actions` | Replaced by the header + tab bar (see App.tsx). The `.meter*` rules move into a popover style (§6.8 tooltip/popover). | §8 |
| `@media (max-width:1100px)` / `640px` | Keep the breakpoints. At 1100 the side stacks. At 640: tab bar scrolls, header actions collapse into a menu, drawer goes 100vw. | §8 |
| Every remaining hex / `rgba()` | → semantic token. Must reach zero (§9 grep). | §9 |

### `ui/src/ui.tsx` (76 lines)

| Export | Change | Effort |
|---|---|---|
| `Chip` | Markup unchanged (`span.chip.chip-${tone}`). The new CSS turns it into dot + text. | CSS |
| `STATUS_TONE` | Remap to signals (§4 status mapping): `proposed`→amber (wait), `pending`→amber, `approved`/`executed`/`auto`/`active`→green (accent), `rejected`/`denied`→red, `hibernating`→neutral (idle, not amber), `merged`/`retired`→neutral. Keep the tone *names* so the CSS classes still match. | S |
| `StatusChip` | Use human labels (§4 table): `pending` → "Waiting on owner", `executed` → "Executed", `auto` → "Auto", `proposed` → "Proposed", etc. Add a `STATUS_LABEL` map. Never render raw enum strings. | S |
| `VERDICT_TONE` / `VerdictChip` | Labels: `allow` → "Allowed", `require_approval` → "Needs approval", `deny` → "Blocked". Add an optional `humanOnly?: boolean` prop. When it is true the label is "Human only" (redline). | S |
| `ResidencyChip` | **Stop using a chip.** Render `<span className="mono-sm dim">{r}</span>` (`IN`, `UAE`, `GLOBAL`). The UAE box treatment lives in OrgGraph. | S |
| `Card` | Add an optional `sub?: ReactNode` (subline next to the title) and `foot?: ReactNode` (panel foot). Markup: `section.card > header.card-h > h2 + span.card-sub + .card-r`, then `.card-b`, then optional `footer.card-f`. Add `flush?: boolean` for table bodies (no padding). | S |
| `Empty` | One caption line + optional action prop (§6.10). | S |
| `Skeleton` | Static faint rows, no animation. | S |
| `ReasonDialog` | `tone="danger"` → confirm button `.btn.btn-danger` (red text), not a red fill. Textarea per §6.7. | S |
| `Toasts` | Dot + text per tone, §6.8. | S |
| **`Tag`** | **New export.** `({children}) => <span className="tag">{children}</span>` for `SYNTHETIC DATA`, rule ids and similar. | New |
| **`Dot`** | **New export.** `({tone}) => <i className={"dot dot-" + tone} aria-hidden />` (6 px), for legends and timelines. | New |
| **`Tabs`** | **New export.** `({items, value, onChange})`: underline tabs with `role="tablist"`, used by the App tab bar and in-panel filters (§6.2). | New |
| **`Dial`** | **New export,** moved from OrgGraph. `({level, locked, lockReason, readOnly, onPick})` renders `.dial` (§6.5). Used by OrgGraph, Ledger, DetailPanel and the Autonomy panel. | New |

### `ui/src/Mark.tsx`: New

```tsx
// Logo B "Thread" (recommended; Minhaj's pick pending). Swap this file to change the mark everywhere.
export function Mark({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" role="img" aria-label="mycelium" className="mark">
      <path d="M3 21L6 21A3 3 0 0 0 9 18L9 18A3 3 0 0 0 6 15L6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3L6 3A3 3 0 0 1 9 6L9 6A3 3 0 0 0 12 9L12 9A3 3 0 0 0 15 6L15 6A3 3 0 0 1 18 3L18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15L18 15A3 3 0 0 0 15 18L15 18A3 3 0 0 0 18 21L21 21"
        fill="none" stroke="currentColor" strokeWidth={3.5} strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="3" cy="21" r="3" fill="var(--color-accent)" />
    </svg>
  );
}
```

The path is generated by `brand/v2/logo/marks.py` (`mark_svg("thread", …, small=True)`). Don't hand-edit it.

## 2. App shell

### `ui/src/App.tsx` (322 lines), M

| Area (lines) | Change |
|---|---|
| Header `header.top` (250–267) | Replace with a 48 px `header.top`: `<Mark/>` + "mycelium" (15/600) + 1 px divider + company name (`org.data.company.name`, 500) + outlet summary (secondary; derive from `org.data.partitions`, e.g. "5 outlets · Hyderabad 4, Dubai 1"; if that can't be derived, omit it) · spacer · sim time (mono, secondary: `sim 22 Dec 23:53 IST`) · live dot + "running" (accent) or "replay" (memory) or "offline" (redline) · `CostMeter` as a compact ghost button showing `fmtUsd(usd)` that opens a popover with the current meter content · `<Tag>SYNTHETIC DATA</Tag>` when `company.synthetic`. **Delete** the `◉` logo glyph and the "glass box · everything the organism did, and why" sub (it moves to the page `<title>` and README). |
| Header actions (264–267) | Move into the right end of the new **tab bar**, in this order: ghost "Replay" (toggles the ReplayBar), ghost "Load synthetic week", secondary "Run the story" (no ▶), primary "Run weekly reconciliation". Busy labels stay as they are ("Loading…", "Running…"). |
| **Tab bar** | **New**, 44 px, under the header: `<Tabs items={["Decisions","Org","Memory","Forecast","Council"]}>`. State `tab`, synced to `?tab=` (read on load, `history.replaceState` on change, and keep `?replay=`). |
| `CostMeter` (33–50) | Keep the data logic. Render a trigger (live `fmtUsd` value, mono) + a popover containing "Cost N tokens · $", "Served by …" and the per-cell `details`. Style it as an overlay (§6.8). |
| Offline banner (271) | §6.10 strip under the tab bar. Same text. |
| `ReplayBar` placement | Directly under the tab bar, shown while replaying or when "Replay" is toggled on. |
| `main.grid` (275–300) | Replace with tab routing inside `.page`. |

Tab routing:

| Tab | Layout |
|---|---|
| Decisions | `<KpiStrip/>` (new, below), `<Timeline/>`, then `.grid`: `<Ledger/>` \| `<AutonomyPanel/>` (new) |
| Org | `.grid`: `<OrgGraph/>` \| side = the selected `EvolutionRecord` summary (inline, reusing EvolutionPanel's body) or the selected cell's dials |
| Memory | `<MemoryTraces/>` (it already has graph + stats; give it the 8/4 split, see below) |
| Forecast | `.grid-6-6`: `<ForecastCard/>` (if `isFood && live`) + `<RouterCard/>` (if `isFood`), then `<ScoreboardCard/>`, then `<WhatIfCard/>` |
| Council | `<CouncilCard/>` |

Keep all handlers, polling and dialogs exactly as they are. The `StoryModal` steps can call `setTab` when a step names a surface; this is optional.

### `ui/src/KpiStrip.tsx`: New

One panel, 4 cells (§6.9). **Only live values. Omit a tile if its source is empty.** The mock shows pitch-eval figures (139/139, +0.17%), but the app must not hard-code them.

| Tile | Eyebrow | Value | Caption | Source |
|---|---|---|---|---|
| 1 | `DRAFTED DISPUTES` | `fmtInr(sum)` | "N drafts · each linked to its evidence" | `decisions` where `capability === "payout.raise_dispute"` and status ≠ rejected/denied; sum `proposed_action.amount` |
| 2 | `MEMORY READ ACROSS CELLS` | `cross_cell_reads` / `reads` | "`fmtPct(cross_cell_share)` of reads · synthetic" | `memoryReads.totals` |
| 3 | `SPEND THIS RUN` | `fmtUsd(total usd)` | "`fmtNum(tokens)` tokens · estimated" | `costs` (sum over cells) |
| 4 | `WORLD ENGINE` | `fmtPct(world_win_rate)` + ` / fmtPct(bar)` | dot idle + "below the bar, stays in shadow", or dot accent + "promoted" | `forecast.route` (`world_win_rate`, `needed_win_rate`) or scoreboard rows. Omit when there's no forecast. |

## 3. Decisions tab

### `ui/src/Ledger.tsx` (61 lines), M

| Line | Change |
|---|---|
| :23 `Card "Decision ledger"` | Title "Ledger", `sub="every decision, with its dial and verdict"`, `flush`. The right slot holds the filter tabs (keep the `FILTERS` logic and use `<Tabs>` or the restyled `.pill`). Add counts, e.g. `Waiting 3`. |
| :33 thead | Columns: **Time** (mono, `fmtClock(created_at)`) · **Capability** (mono, `d.capability`) · **Cell** (cell name) · **Subject** (secondary: outlet / order from `proposed_action.params`, falling back to `partition_id`) · **Amount** (mono, right, `fmtMoney`, `—` when null) · **Dial** (read-only `<Dial>` from the cell's `autonomy[capability]`, locked when a human-touch line in `org.human_touch_lines` matches the capability) · **Status** (`<StatusChip>`) · actions. |
| :38 `c-type` (humanized type + sub) | Becomes the Capability + Time columns. Drop `humanize()` here because capability names are shown as code. |
| :42–43 `c-policy` (VerdictChip + LineChips) | **Removed from the table.** Fold it into Status: when `policy.verdict === "deny"` with `matched_line_ids`, the status is "Human only" (redline). The full policy stays in the drawer. On mobile, keep it as line 2. |
| :45–49 actions | Pending rows only: `btn btn-sm btn-primary` "Approve" + `btn btn-sm btn-ghost` "Reject". |
| Row select | Unchanged (`tr.row.sel`, `.future`). |

Ledger needs `org` (for dials and lines). Pass `org.data` from App.

### `ui/src/AutonomyPanel.tsx`: New (extracted from OrgGraph's dial UI)

- Panel "Autonomy", sub "two rejections drop a step".
- Rows: each capability that has a dial, across the cells in `org.data.cells[].autonomy`. Mono capability name, a caption with the cell name, and on the right an interactive `<Dial>` whose `onPick` opens the existing `dialAsk` ReasonDialog.
- Locked rows: caption "Cell · **human only** for <line subject>" in redline.
- Body foot paragraph: the human-touch lines from `org.data.human_touch_lines`, in body text. The forbidden clause is in redline.
- Panel foot: primary `btn` "Review N waiting" (selects the first pending decision) + ghost "History" (switches the ledger filter to all).

### `ui/src/Timeline.tsx` (99 lines), M

- **Add lanes view** (default) above the list. An SVG lane chart (§6.6), with one lane per group in the existing `GROUPS` (Payouts / Kitchen / Customer / Owner, using the same grouping function the filter pills use). The x axis is sim time across the day. Each event is a 6 px dot coloured by signal:
  - accent = acted/executed
  - wait = needs owner
  - memory = memory/evolution
  - idle = other

  It has a 1 px now line (or the replay position). Legend in the panel head right: dot "acted" · dot "needs owner" · dot "memory". Clicking a dot selects the related decision (`payload.decision_id` when present).
- :60 filter `.pills` → `<Tabs>` filters, kept in the head right after the legend, or dropped if the lanes cover it. Dropping it is the implementer's call; keep the list filter either way.
- :67 `.evo-strip` (violet tinted bar) → **moves to the Org tab** as a plain list ("Evolution · 2 records", rows with a memory dot). Delete it here.
- :79 `ol.events` list → keep it below the lanes as a collapsible "All events" (`<details>`), styled as a `.tbl-sm` (time mono · who · what). `.evo-row` loses its violet tint and left border and gets a memory dot instead.
- :96 foot → panel foot caption "live · polling every 3s" / "replay · up to event #N".

### `ui/src/DetailPanel.tsx` (192 lines), M

Target: `ui-mock-detail.png`.

- Drawer 560 px, §6.8.
- **Head:** status dot + title (humanized decision type, e.g. "Dispute draft") + mono capability, with a ghost "Close" on the right.
- **Headline:** amount in `--text-display` (stretch 112%) + secondary "drafted claim · Zomato order 0256" (from params). For decisions without an amount, the headline is the action kind in `--text-title`.
- **Rationale paragraph:** body, `--color-text-body`.
- **`.kv`** rows, unboxed:
  - Cell (name · partition)
  - Dial (read-only `<Dial>`)
  - Policy (verdict badge · "external-facing" · "reversible" text from `proposed_action`)
  - Routed to
  - Residency (mono text, no chip)
  - Without sharing (when `from_shared_memory` is non-empty, show the line "With private memory, this claim is never made.")
- **Evidence:** eyebrow `EVIDENCE · N`, then each evidence item is a row (not a card): memory dot + title (500) + mono-small source line + body caption. Replace the blue "ev" chips.
- **Findings table** (:19–27) → `.tbl.tbl-sm`, unchanged columns.
- **Draft / preview:** the `.draft` mono block (§ styles).
- **Sticky foot:** primary "Approve and send" · secondary "Edit draft" · ghost "Reject" · right ghost "Export why". Map these to the existing handlers. If "Edit draft" or "Export why" have no handler today, **don't add them**: leave them out rather than ship dead buttons.
- Remove all tinted chips: routed-to and synthetic become `.tag`, amber draft becomes a wait dot + "Draft".

## 4. Org tab

### `ui/src/OrgGraph.tsx` (118 lines), M

Target: `ui-mock-org.png`.

- Panel "Org", sub "N cells · M partitions". Legend on the right: acting / waiting on owner / red line hit / changed.
- Keep the existing tree data and recursion, but render it as a **top-down tree** with orthogonal 1 px connectors (`--color-border-strong`; connectors to newly created cells use `--color-accent`).
  - Node box: 112–136 px wide, radius 6, bg `--color-panel`, 1 px border. A status dot + name (13/500) sits over the partition in mono-small.
  - Selected or changed node border: `--color-memory`. New cells get an accent border.
  - If a horizontal tree is too much work for the deadline, keep the nested list (`ul.tree`) with the same node styling and 1 px connector lines. The colour and type rules matter more than the geometry.
- UAE partition cells sit inside a dashed `--color-border-strong` box captioned `UAE RESIDENCY` (`--text-label`).
- Memory link (cross-cell read): a 1 px dashed `--color-memory` connector with a caption "memory read · <kind>".
- :15–17 dial radios → removed from the tree nodes and moved to `AutonomyPanel` / the side panel (`<Dial>`).
- :30 `.edge-badge` (violet pill with glow) → small mono-small caption on the connector, in memory colour. `dead` = struck faint, `prop` = wait colour. No pill, no glow.
- :54 pending restructure `chip chip-amber chip-btn` → wait dot + "Restructure proposed" link-button.
- :108 right slot violet replay Chip → `.tag` "REPLAY #N" in memory text.
- :115 foot caption: unchanged copy.
- Panel foot: "Active cells 8 → 10 · Org tokens/day 2,750.9 → 3,172 · `evo_…` id" when an evolution record is selected (values from the record).

### `ui/src/EvolutionPanel.tsx` (158 lines), M

- On the Org tab, its body renders **inline in the side column** for the most recent or selected record. Keep the drawer (`.panel.panel-evo`, 680) for opening from elsewhere.
- **Head:** memory dot + "Split" / "Merge" + mono rule id (`split.v1`) + secondary "Revert" button (danger text when applied).
- **Reason paragraph:** body.
- **`tbl-checks`:** columns Check · Value · Threshold, with a status dot per row (accent passed, redline failed) **instead of ✓/✗ cells and tinted fail rows**. Values are mono and right aligned.
- **`tbl-evo` (before → after):** eyebrow `BEFORE → AFTER`, mono values `53 → —`. Good/bad colouring becomes text colour only (accent / redline), never a background.
- `.evo-flow .arrow` → plain `→` text.
- Status chips → badges (§6.3). The owner-yes amber chip becomes wait dot + "Owner approved".
- `.evo-ev` cards → evidence rows, same as DetailPanel. `.evo-mem` blue summary → memory dot row.
- Foot: "Evidence: N decisions" caption.

## 5. Memory tab

### `ui/src/MemoryTraces.tsx` (360 lines), S/CSS

- Layout: graph (8 col) | stats + recent (4 col).
- SVG: nodes are 6 px dots (cells `--color-text`, ingest sources `--color-idle`), edges are 1 px `--color-border-strong`, and cross-cell edges are 1.5 px `--color-memory`. No glow and no fills. Edge hit-areas stay as they are.
- `.mt-legend` dots → `<Dot>`.
- `.mt-stats` → three stat cells like the KPI strip (eyebrow + 24 px value). `.is-accent` becomes the value in `--color-text` plus an accent dot (the number itself is not green).
- `.mt-tip` → tooltip (§6.8).
- `.mt-recent` → `.tbl-sm` rows: time mono · reader → author · kind.
- `.modal.modal-wide` → §6.8 modal.

## 6. Forecast tab

### `ui/src/ForecastCard.tsx` (102 lines), CSS + S

- Card title "Prediction". The chips become a `.tag` or text.
- `.prep-n` (28 px / 700) → KPI value style (24/32 600) + caption.
- `.range-*` (§6.6 ranges):
  - track 4 px `--color-raised`
  - band = 1 px outline box `--color-border-strong` (no blue tint)
  - p50 2 px text colour
  - prep 2 px accent
  - cap dashed redline
- `.range-key` swatches → line-sample + caption.
- `.conf` / `.bar` / `.bar-f` (gradient amber → accent) → §6.6 win bar: 4 px rail with a solid `--color-text-secondary` fill. **No gradient.**
- `.kv` unboxed. `.reasons` body caption list.

### `ui/src/RouterCard.tsx` (110 lines), CSS + S

- `.rt-grid` / `.rt-side.picked`: picked side gets a 1 px `--color-border-strong` border plus an accent dot on its label. No tint.
- `.rt-p50.big` → KPI value style.
- `.rt-drivers` teal chips → plain list of `driver · weight` in mono-small.
- `.winbar`: rail + fill per §6.6. `.mark.promote` / `.mark.demote` are 1 px dashed ticks. `.lg` labels are mono-small faint (`promote ≥ 60%`).

### `ui/src/Scoreboard.tsx` (86 lines), CSS + S

- Card "Referee scoreboard". `tbl-score` → §6.4.
- `td.good` (green 700) → text colour 500 plus an accent dot. No bold green.
- `.mini` bars → §6.6 win bar (4 px, threshold tick).
- `.calib*` rows: label · 4 px track · value. `.calib-f.warn` fill becomes `--color-wait`, which is the only coloured fill allowed: a 4 px data bar, not a surface.
- `.limits` → caption list in secondary. `.score-note` caption.
- Button "Backtest" stays a secondary `.btn`.

### `ui/src/WhatIf.tsx` (178 lines), CSS + S

- Card title "What-if". The teal chip becomes a `.tag`.
- `.form` grid stays. `.field .lbl` → §6.7 label. Sliders per §6.7, with values in mono.
- `.toggle` switch → 2-option segmented ("Off" / "On") reusing `.dial` styles (`<Dial>`-like markup, or a tiny `Segmented` inside the file).
- `.whatif-out`: drop the dashed top border and use a subtle divider. `.whatif-prices b` → 24/32 600.
- `.deltas` / `.delta` cards (`.delta.big` tinted accent) → a row of stat cells with dividers (like the KPI strip). `dd.good` / `dd.bad` → accent / redline **text**.

## 7. Council tab

### `ui/src/Council.tsx` (147 lines), CSS + S

- Layout: sessions (8) | convene form (4).
- The amber chip in the card head becomes a wait dot + "N open".
- `.session`: a row group with a subtle divider (not a box). `.q` (15 px) → `--text-heading`.
- `.pos pos-{tone}` → position rows. The tone becomes a dot (accent / wait / redline / idle) next to the cell name; no tinted cards. `.pos-ev` evidence → memory-dot rows.
- `.reco` → body with an eyebrow `RECOMMENDATION`. `.dissent` → body with eyebrow `DISSENT` in the wait colour.
- `.session-dec` → a status badge. `.older` → a collapsed `<details>`.
- The convene form uses §6.7 inputs, with a primary "Convene" button.

## 8. Replay

### `ui/src/Replay.tsx` (115 lines), CSS + S

- `.replay` → a 40 px strip under the tab bar, panel bg, bottom border. `.is-live` hides the strip, and the header shows "running".
- `.replay-play` → ghost icon button (play/pause 16 px SVG, no ▶ glyph). Speed toggle → 2-option segmented "1×" / "4×" (**not** `btn-primary` when 4×).
- `.replay-track` → 2 px `--color-raised` rail. `.replay-ticks .tick-{dot}` → 6 px signal dots (same mapping as the timeline). `.replay-now` → 1 px `--color-memory` line + 10 px thumb in `--color-text`.
- `.replay-pos` mono-small. `.replay-sentence` body secondary.
- `StoryModal`: §6.8 modal. `.step.ok` = accent dot, `.step.run` = wait dot, and the `.spin` spinner becomes a dot that pulses its opacity (0.4 ↔ 1, 1 s; off under reduced motion). `.mark` glyphs become dots.

## 9. Unchanged

These files need no change:

- `api.ts`, `types.ts`, `usePoll.ts`, `replay.ts`.
- `format.ts`. Optionally add `fmtCap = (s) => s` and export `fmtClock` usage for ledger times. No behaviour change.

## 10. Done check

- `grep -nE "#[0-9a-fA-F]{3,8}\b|rgba?\(" ui/src/styles.css ui/src/*.tsx` prints nothing outside comments. Inline `style={{color:"#…"}}` count too.
- `grep -n "border-radius" ui/src/styles.css` only uses `var(--radius-sm)`, `var(--radius-md)` or `50%`.
- `grep -n "gradient\|box-shadow" ui/src/styles.css` only shows `--shadow-overlay`, `--focus-ring`, the tab underline and the selected-row inset.
- `npm run build` passes (`tsc --noEmit && vite build`).
- Screenshot at 1440×900 with the synthetic week loaded, compared against `brand/v2/ui-mock.png`. Then set `document.documentElement.dataset.theme = "light"` and compare against `ui-mock-light.png`.
