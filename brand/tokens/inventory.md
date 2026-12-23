# Glass box: current values -> brand tokens

Snapshot of `ui/src/styles.css`, for the re-skin. The components (`*.tsx`) hard-code no colours, sizes or radii;
their inline styles are positions and widths only, so `styles.css` is the whole job.

`X @ n%` means `color-mix(in srgb, var(--my-X) n%, transparent)`; an 8-digit hex keeps its own alpha.

## Decide first

1. **Green means two things today:** 'the AI did it' and plain 'good / selected / primary'. The brand says lime = AI acted
   on its own. So: owner's Approve button -> `human`; cross-cell reads -> `memory`; dial AUTO -> `auto`; focus, selected row -> `accent`.
2. **Violet (evolution) has no token.** It is the demo's split moment. Suggest `accent` (growth), or add a `growth` token.
3. **Blue, teal, orange have no token.** Suggestions are in the table; with one accent these become neutral or memory.

## Colours

| now | uses | token | note | where |
|---|---|---|---|---|
| `var(--blue)` | 14 | NEEDS DECISION (blue) | links -> memory; dial 'suggest' -> human; forecast bands -> text-2 | `.chip-blue`, `.link`, `.dial-opt.on-0`, `.ev details summary` +10 |
| `#6aa8ff` | 1 | NEEDS DECISION (blue) | links -> memory; dial 'suggest' -> human; forecast bands -> text-2 | `:root` |
| `#6aa8ff55` | 1 | NEEDS DECISION (blue) | links -> memory; dial 'suggest' -> human; forecast bands -> text-2 | `.chip-blue` |
| `#6aa8ff12` | 1 | NEEDS DECISION (blue) | links -> memory; dial 'suggest' -> human; forecast bands -> text-2 | `.chip-blue` |
| `#6aa8ff44` | 1 | NEEDS DECISION (blue) | links -> memory; dial 'suggest' -> human; forecast bands -> text-2 | `.range-band` |
| `#6aa8ff88` | 1 | NEEDS DECISION (blue) | links -> memory; dial 'suggest' -> human; forecast bands -> text-2 | `.range-band` |
| `#6aa8ff66` | 1 | NEEDS DECISION (blue) | links -> memory; dial 'suggest' -> human; forecast bands -> text-2 | `.k-band` |
| `#f09a5a` | 1 | NEEDS DECISION (orange) | one chip tone: suggest human | `:root` |
| `var(--orange)` | 1 | NEEDS DECISION (orange) | one chip tone: suggest human | `.chip-orange` |
| `#f09a5a55` | 1 | NEEDS DECISION (orange) | one chip tone: suggest human | `.chip-orange` |
| `#f09a5a12` | 1 | NEEDS DECISION (orange) | one chip tone: suggest human | `.chip-orange` |
| `var(--teal)` | 2 | NEEDS DECISION (teal) | deterministic / calibration: suggest memory or text-2 | `.chip-teal`, `.calib-f` |
| `#4cc9d8` | 1 | NEEDS DECISION (teal) | deterministic / calibration: suggest memory or text-2 | `:root` |
| `#4cc9d855` | 1 | NEEDS DECISION (teal) | deterministic / calibration: suggest memory or text-2 | `.chip-teal` |
| `#4cc9d812` | 1 | NEEDS DECISION (teal) | deterministic / calibration: suggest memory or text-2 | `.chip-teal` |
| `var(--violet)` | 7 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.chip-violet`, `.edge-badge`, `.evo-strip-l`, `.events li.evo-row` +3 |
| `#b69cff0d` | 2 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.evo-strip`, `.events li.evo-row` |
| `#b69cff` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `:root` |
| `#b69cff55` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.chip-violet` |
| `#b69cff12` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.chip-violet` |
| `#2a2145` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.edge-badge` |
| `#b69cff88` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.edge-badge` |
| `#3a2d63` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.edge-badge:hover` |
| `#b69cff33` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.evo-strip` |
| `#b69cff44` | 1 | NEEDS DECISION (violet) | evolution (split, federate, reclaim): no semantic token yet | `.cell.hl` |
| `var(--accent-d)` | 6 | accent @ 30-40% | filled primary buttons and toggles | `.btn-primary`, `.toast-ok`, `.toggle input:checked + .sw`, `.delta.big` +2 |
| `#1e6b4d` | 2 | accent @ 30-40% | filled primary buttons and toggles | `:root`, `.btn-story` |
| `#26825d` | 1 | accent @ 30-40% | filled primary buttons and toggles | `.btn-primary:hover:not(:disabled)` |
| `#2a8a64` | 1 | accent @ 30-40% | filled primary buttons and toggles | `.btn-story` |
| `var(--accent)` | 19 | auto (= accent) | green. SPLIT BY MEANING, see notes | `:focus-visible`, `.logo`, `.btn-primary`, `.pill.on` +15 |
| `var(--green)` | 10 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.chip-green`, `.dial-opt.on-2`, `.tick.ok`, `.tbl-evo td.good b` +5 |
| `#58d6a00d` | 3 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.delta.big`, `.reco`, `.mt-stat.is-accent` |
| `#58d6a0` | 2 | auto (= accent) | green. SPLIT BY MEANING, see notes | `:root` |
| `#58d6a012` | 2 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.chip-green`, `.row.sel` |
| `#58d6a066` | 2 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.btn-story`, `0%` |
| `#58d6a000` | 2 | auto (= accent) | green. SPLIT BY MEANING, see notes | `70%`, `100%` |
| `#58d6a055` | 1 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.chip-green` |
| `#58d6a01a` | 1 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.pill.on` |
| `#58d6a026` | 1 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.step.ok .mark` |
| `#58d6a033` | 1 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.rt-side.picked` |
| `#58d6a014` | 1 | auto (= accent) | green. SPLIT BY MEANING, see notes | `.mt-node.is-hl rect` |
| `#0b0f14` | 1 | bg | page | `:root` |
| `#08110d` | 1 | bg | text on a filled accent | `.dial-opt.on` |
| `#0a0e13` | 3 | bg-deep | wells: drafts, previews, inputs | `.draft, .preview`, `textarea`, `select, input[type="number"]` |
| `#141b23` | 1 | card |  | `:root` |
| `var(--amber)` | 6 | human | amber: waiting for the owner | `.chip-amber`, `.dial-opt.on-1`, `.bar-f`, `.edge-badge.prop` +2 |
| `#f0b44c` | 1 | human | amber: waiting for the owner | `:root` |
| `#f0b44c55` | 1 | human | amber: waiting for the owner | `.chip-amber` |
| `#f0b44c12` | 1 | human | amber: waiting for the owner | `.chip-amber` |
| `#3a2f17` | 1 | human | amber: waiting for the owner | `.edge-badge.prop` |
| `#f0b44c88` | 1 | human | amber: waiting for the owner | `.edge-badge.prop` |
| `#232d38` | 1 | line |  | `:root` |
| `#2f3b49` | 1 | line-strong |  | `:root` |
| `#58a6ff14` | 1 | memory | blue: evidence ids, links, traces | `.ev-id` |
| `#58a6ff44` | 1 | memory | blue: evidence ids, links, traces | `.ev-id` |
| `#58a6ff2a` | 1 | memory | blue: evidence ids, links, traces | `.ev-id:hover` |
| `var(--red)` | 11 | redline |  | `.err`, `.chip-red`, `.range-cap`, `.k-cap` +6 |
| `#f06a6a` | 1 | redline |  | `:root` |
| `#f06a6a55` | 1 | redline |  | `.chip-red` |
| `#f06a6a12` | 1 | redline |  | `.chip-red` |
| `#f06a6a10` | 1 | redline |  | `.tbl-checks tr.fail td` |
| `#f06a6a0d` | 1 | redline |  | `.dissent` |
| `#f06a6a44` | 1 | redline |  | `.dissent` |
| `#f06a6a26` | 1 | redline |  | `.step.bad .mark` |
| `#8a3a42` | 2 | redline @ 15-35% | danger buttons, error banner and toast | `.btn-danger`, `.toast-err` |
| `#3a1f23` | 1 | redline @ 15-35% | danger buttons, error banner and toast | `.banner` |
| `#6b2f36` | 1 | redline @ 15-35% | danger buttons, error banner and toast | `.banner` |
| `#4a2227` | 1 | redline @ 15-35% | danger buttons, error banner and toast | `.btn-danger` |
| `#5e2a30` | 1 | redline @ 15-35% | danger buttons, error banner and toast | `.btn-danger:hover:not(:disabled)` |
| `#2a1518` | 1 | redline @ 15-35% | danger buttons, error banner and toast | `.toast-err` |
| `#0009` | 1 | shadow-card / black @ 25-65% | scrims and drop shadows; keep black in both themes | `.scrim` |
| `#000a` | 1 | shadow-card / black @ 25-65% | scrims and drop shadows; keep black in both themes | `.modal-bg` |
| `#0008` | 1 | shadow-card / black @ 25-65% | scrims and drop shadows; keep black in both themes | `.toast` |
| `#0006` | 1 | shadow-card / black @ 25-65% | scrims and drop shadows; keep black in both themes | `.replay` |
| `#11171e` | 1 | surface | raised surface | `:root` |
| `#ffd479` | 1 | synthetic | the SYNTHETIC badge | `.chip-synthetic` |
| `#ffd47988` | 1 | synthetic | the SYNTHETIC badge | `.chip-synthetic` |
| `#ffd47922` | 1 | synthetic | the SYNTHETIC badge | `.chip-synthetic` |
| `#eafff5` | 3 | text | text on tinted fills | `.btn-primary`, `.toggle input:checked + .sw::after`, `.btn-story` |
| `#e3e9ef` | 1 | text |  | `:root` |
| `#ffc9c9` | 1 | text | text on tinted fills | `.banner` |
| `#ffd5d5` | 1 | text | text on tinted fills | `.btn-danger` |
| `#cfffe9` | 1 | text | text on tinted fills | `.toast-ok` |
| `#ffd0d0` | 1 | text | text on tinted fills | `.toast-err` |
| `#ffffff08` | 5 | text @ 3-10% | neutral hover and track fills | `.chip`, `.row:hover`, `.events li.clickable:hover`, `.sk-line` |
| `#ffffff10` | 3 | text @ 3-10% | neutral hover and track fills | `.dial-opt:hover`, `.bar`, `.winbar-track` |
| `#ffffff18` | 2 | text @ 3-10% | neutral hover and track fills | `.btn:hover:not(:disabled)`, `.sk-line` |
| `#ffffff06` | 2 | text @ 3-10% | neutral hover and track fills | `.mt-empty`, `.mt-node-ingest rect` |
| `#ffffff0d` | 1 | text @ 3-10% | neutral hover and track fills | `.btn` |
| `#ffffff0a` | 1 | text @ 3-10% | neutral hover and track fills | `.range-track` |
| `#ffffff14` | 1 | text @ 3-10% | neutral hover and track fills | `.mini` |
| `#ffffff1a` | 1 | text @ 3-10% | neutral hover and track fills | `.toggle .sw` |
| `#b8c4d0` | 5 | text-2 | secondary text | `.preview`, `.events .what`, `.reasons.small`, `.evo-pill` +1 |
| `#8795a5` | 1 | text-2 | secondary text | `:root` |

## Font sizes

| now | uses | token | where |
|---|---|---|---|
| 12px | 26 | size-xs | `code, .mono`, `.sub`, `.err`, `.meter-cells` +22 |
| 11px | 11 | size-2xs | `.chip-synthetic`, `.tbl th`, `.kv dt`, `.mono.wrap` +7 |
| 12.5px | 10 | size-xs | `.tbl-sm td, .tbl-sm th`, `.draft, .preview`, `.events li`, `.tbl-ledger .c-cell` +6 |
| 13px | 8 | size-sm | `.simtime`, `.meter`, `.card-h h2, .panel-h h2`, `.prep-n .dim` +4 |
| 14px | 5 | size-sm | `body`, `.tbl-checks td.tick`, `.whatif-prices`, `.reco` +1 |
| 11.5px | 5 | size-2xs | `.foot`, `.chip`, `.preview`, `.chip-btn` +1 |
| 10px | 3 | size-2xs | `.chip b`, `.edge-badge`, `.mt-node text` |
| 10.5px | 3 | size-2xs | `.slider-ticks`, `.tbl-score td[data-l]::before`, `.mt-stat .sub` |
| 17px | 2 | size-lg | `.brand h1`, `.mt-stat dd` |
| 26px | 2 | size-xl | `.logo`, `.rt-p50 .big` |
| 16px | 2 | size-md | `.panel-h h2`, `.amt` |
| 18px | 2 | size-lg | `.amt`, `.delta dd` |
| 20px | 2 | size-lg | `.kv.big dd`, `.whatif-prices b` |
| 15px | 2 | size-md | `.modal h3`, `.session .q` |
| 28px | 1 | size-xl | `.prep-n` |
| 22px | 1 | size-xl | `.whatif-prices b` |
| 13.5px | 1 | size-sm | `.step` |
| 19px | 1 | size-lg | `.mt-stat dd` |
| 9.5px | 1 | size-2xs | `.mt-col-h` |

## Radii

| now | uses | token | where |
|---|---|---|---|
| 8px | 16 | radius-sm | `.btn`, `.dial`, `.draft, .preview`, `.kv > div` +12 |
| 99px | 10 | radius-pill | `.chip`, `.pill`, `.bar`, `.bar-f` +6 |
| 9px | 5 | radius-md | `.cell`, `.ev`, `.toast`, `.rt-side` +1 |
| var(--radius) | 4 | radius-md (same 10px) | `.top`, `.banner`, `.card`, `.replay` |
| 2px | 4 | radius-xs | `.range-prep`, `.range-key i`, `.replay-ticks .tick`, `.mt-dot` |
| 6px | 3 | radius-sm | `.sk-line`, `.range-track`, `.ev-id` |
| 50% | 3 | keep (circle) | `.toggle .sw::after`, `.step .mark`, `.spin` |
| 5px | 2 | radius-sm | `.calib-track`, `.calib-f` |
| 12px | 1 | radius-md | `.modal` |
| 4px | 1 | radius-xs | `.range-band` |
| 7px | 1 | radius-sm | `.rt-pickers select, .rt-pickers input` |

Sizes under 11px move up to `size-2xs` for legibility. 14px body text moves to `size-md` (15px) or `size-sm` (13px);
the table picks the nearest, so check the dense ledger after the change.

## Fonts and motion

| now | token |
|---|---|
| body system stack | `font-sans` |
| `--mono` stack | `font-mono`, with `features-numbers` |
| transitions .12s / .15s | `duration-instant` |
| .3s bar width | `duration-quick` |
| .5s highlight | `duration-base` + `ease-grow` |
| panel slide .15s ease-out | `duration-quick` + `ease-grow` |
| spinner, skeleton, pulse loops | keep |
