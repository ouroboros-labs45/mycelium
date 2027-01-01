# Mycelium design system (next)

Tokens live in `ui/src/next/styles/tokens.css`. This file says what they mean and when to use them.
Brief: `ux-spec-v1.md` (page map, navigation, engineered details). Direction: `out/redesign/direction.md`.

## Settings
| Dial | Value | Why |
|---|---|---|
| Variance | 3 / 10 | One signature element (the thread). Everything else repeats so an owner learns it once. |
| Motion | 3 / 10 | Motion only shows cause (row becomes finding, helper splits, panel opens from its row). Nothing loops. |
| Density | 7 / 10 | Lists are Linear-dense (14/20 rows, 44 px hit). Reading text (drafts, findings) is 16/24. |

## Colour
Light only. Paper white, plum ink, amber for two meanings, red for one.

| Token | Hex | Use | Contrast on white |
|---|---|---|---|
| `--text` | #2A0A1F | all body text, primary button fill | 18.1 |
| `--text-2` | #5E4556 | secondary text, labels | 8.5 |
| `--text-3` | #76606F | faint text, timestamps (never for anything you must read to act) | 5.7 |
| `--thread` | #C27C00 | the thread line only | 3.4 (graphic) |
| `--money` | #8A5300 | an amount that was found or recovered | 6.3 |
| `--danger` | #B3200E | broken, failed, error | 6.7 |
| `--done` | #1F6B3A | finished (always with the word) | 6.5 |
| `--line-control` | #8F7F8B | input and button borders | 3.8 |
| `--line-hair` / `--line-rule` | #E6E0E5 / #CFC6CD | dividers (decorative, never the only boundary of a control) | — |
| `--bg-sunk` / `--bg-selected` | #F7F5F7 / #F1EBF0 | rail, table head / selected row | ink ≥ 15 on both |

Rules: amber is never a fill behind text except the 1 s wash when an amount is first found. No cream, no beige panels. Colour is never the only signal: status = small square mark + word.

## Type
One family: **Archivo** (OFL, variable weight and width, vendored in `ui/src/front/assets/`).
- Titles: Archivo at width 118%, weight 700, tracking -0.01em.
- Everything else: Archivo at width 100%.
- Scale: 12/16, 14/20, 16/24, 20/28, 28/32, 48/52. At most 5 sizes on one page. 48 is for the one number a page exists to show (Rewind total), nowhere else.
- Numbers: `font-variant-numeric: tabular-nums`, right aligned in tables, currency always written (₹ or AED), Indian grouping for INR (1,84,300), Western for AED (18,430).
- No italics for decoration. No serif. No all-caps labels longer than one word; badges are small caps-free words with letterspacing 0.02em.
- Line length 45–75 characters (`--measure: 68ch`).

## Space
4 px base: 4, 8, 12, 16, 24, 32, 48, 64. Inside a group ≤ half of between groups (row padding 12, between sections 32/48). Any empty area over 96 px on desktop is logged in `.interface-design/system.md` with its reason.

## Corners
Squircle (superellipse n=4) via `corner-shape: squircle` where supported, plain arcs otherwise.
| Control height | r (arc) | r (squircle, ×1.84) |
|---|---|---|
| 32 | 6 | 11 |
| 40 | 8 | 15 |
| 48 / panels | 10 | 18 |
Nested: inner = outer − gap, never below 2. **No fully rounded ends anywhere.** No pills.

## Motion
Critically damped spring, ω = 30/s → `--ease` (CSS `linear()`), `--dur` 220 ms. No bounce, no loops. Reduced motion: durations go to 0 and the Rewind shows its end state.
Allowed motions: panel slides 16 px + fades from the side it opens; a source row lifts into a finding (height + amber wash); a thread branch draws once (stroke-dashoffset); number counts up once on the Rewind (skippable).

## Components (one owner each, in `ui/src/next/ui/`)
- **Button**: primary (plum fill), secondary (outline `--line-control`), text link. One primary per screen. Labels say the result ("Send reminder").
- **Badge**: `SAMPLE` `REAL` `TEST MODE` `CONCEPT` `PREPARED EARLIER`. Quiet text beside the page title, 12 px, a 6 px square mark. Never a pill.
- **Status**: 6 px square + word. Square colour: text-3 (waiting), thread (working), done, danger.
- **Row**: 44 px min, 14/20, amount right aligned. Hover = `--bg-hover`, selected = `--bg-selected` + 2 px ink mark on the *inside left of the thread*, not a side-tab border.
- **Panel**: detail beside the list on desktop (≥1024), full page on phone. Own URL. Esc and Back close it.
- **Money**: `<Money amount currency found?>`. Found amounts in `--money`.
- **Thread**: SVG line, 2 px, `--thread`. Carries real events only. Branches at splits.

## Accessibility floor
Keyboard for everything, visible focus (2 px ink ring, 2 px offset), 44 px touch targets, skip link, landmarks, live region for approve/reject results, works at 200% zoom and 390 px width, reduced motion respected, no information by colour alone.

## Banned
Pills / fully rounded ends, purple or blue gradients, beige/cream, italic serif kickers, side-tab borders, grids of identical cards, stock hero sections, stat-tile rows, duplicate buttons, "AI-powered", fake buttons.
