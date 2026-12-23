# Glass box: current values -> brand tokens

Snapshot of `ui/src/styles.css`, for the re-skin. The components (`*.tsx`) hard-code no colours, sizes or radii;
their inline styles are positions and widths only, so `styles.css` is the whole job.

`X @ n%` means `color-mix(in srgb, var(--my-X) n%, transparent)`; an 8-digit hex keeps its own alpha.

## Role -> token (decided 23 Dec)

Use this to re-skin: the role decides the token, not the old hue. Notes marked 'my call' are not decisions yet.

Covers all 82 coloured rules.

| role | token | rules | note |
|---|---|---|---|
| Owner approves / waits for the owner | human | `.btn-primary`, `.btn-primary:hover:not(:disabled)`, `.dial-opt.on-1`, `.edge-badge.prop`, `.replay-ticks .tick`, `.chip-amber`, `.chip-orange`, `.calib-f.warn` |  |
| Dial: suggest | human | `.dial-opt.on-0` | outline only, so it differs from approve (filled) |
| Dial: auto (the AI acted) | auto | `.dial-opt.on-2` |  |
| Green chip | auto or text-2 | `.chip-green` | needs a component change: auto only when the AI did it |
| Reject button | text, outline line-strong | `.btn-danger`, `.btn-danger:hover:not(:disabled)` | not an error |
| Other primary action | bg on text (bone button) | `.btn-story` | my call: Run the story is not the AI acting |
| Selected / active | text on line-strong | `.pill.on`, `.row.sel`, `.rt-side.picked`, `.mt-node.is-hl rect` | never lime |
| Focus ring and form controls | text | `:focus-visible`, `.toggle input:focus-visible + .sw`, `.toggle input:checked + .sw`, `input[type="range"]`, `.replay-track input[type=range]`, `.spin` | my call |
| Brand mark | accent | `.logo` |  |
| Evolution (split, merge, federate) | accent | `.chip-violet`, `.edge-badge`, `.edge-badge:hover`, `.evo-strip`, `.evo-strip-l`, `.events li.evo-row`, `.replay.is-replay`, `.replay-ticks .tick-violet`, `.cell.hl` | hibernate uses text-3; needs its own class |
| Memory, evidence, links | memory | `.link`, `.ev details summary`, `.evo-mem summary`, `details.more summary`, `.ev-id`, `.ev-id:hover`, `.mt-kind`, `.mt-edge-cross .mt-edge-line`, `.mt-dot-cross`, `.mt-stat.is-accent`, `.mt-stat.is-accent dd`, `.chip-blue`, `.chip-teal`, `.pos-neutral`, `.replay-ticks .tick-blue` |  |
| Forecast bands and lines | text-2 lines, soil-600 band fill (light theme: line-strong) | `.range-band`, `.range-p50`, `.k-band`, `.k-p50` | neutral data, not status (decided) |
| Score bars | text-2 on a soil-600 track (light theme: line-strong) | `.winbar-fill`, `.mini-f`, `.calib-f` | scores, not memory (decided) |
| Chosen prep, confidence bar | text / text-2 | `.range-prep`, `.k-prep`, `.bar-f` | my call: the baseline may have set it |
| Good / ok, no AI action implied | text-2 | `.tick.ok`, `.tbl-evo td.good b`, `.tbl-score td.good`, `.delta dd.good`, `.delta.big`, `.pos-green`, `.step.ok .mark`, `.toast-ok`, `.reco`, `.winbar .mark.promote, .winbar .lg.promote` |  |
| Error, blocked, red line | redline | `.err`, `.chip-red`, `.toast-err`, `.tick.no`, `.tbl-checks tr.fail td`, `.tbl-evo td.bad b`, `.delta dd.bad`, `.pos-red`, `.step.bad .mark`, `.range-cap`, `.k-cap` |  |
| Disagreement and demotion line | text-2 | `.dissent`, `.winbar .mark.demote, .winbar .lg.demote` | my call: neither is an error |

**Component changes the re-skin needs:** `.btn-primary` is used for Approve and for other actions such as
reconciliation, so Approve needs its own class: `.btn-approve` -> `human`. The green chip and hibernation need the same kind of split.

## Colours

The token column here is the nearest by hue; where the role table disagrees, the role table wins.

| now | uses | token | note | where |
|---|---|---|---|---|
| `var(--blue)` | 14 | memory | see role table | `.chip-blue`, `.link`, `.dial-opt.on-0`, `.ev details summary` +10 |
| `#6aa8ff` | 1 | memory | see role table | `:root` |
| `#6aa8ff55` | 1 | memory | see role table | `.chip-blue` |
| `#6aa8ff12` | 1 | memory | see role table | `.chip-blue` |
| `#6aa8ff44` | 1 | memory | see role table | `.range-band` |
| `#6aa8ff88` | 1 | memory | see role table | `.range-band` |
| `#6aa8ff66` | 1 | memory | see role table | `.k-band` |
| `#f09a5a` | 1 | human |  | `:root` |
| `var(--orange)` | 1 | human |  | `.chip-orange` |
| `#f09a5a55` | 1 | human |  | `.chip-orange` |
| `#f09a5a12` | 1 | human |  | `.chip-orange` |
| `var(--teal)` | 2 | memory |  | `.chip-teal`, `.calib-f` |
| `#4cc9d8` | 1 | memory |  | `:root` |
| `#4cc9d855` | 1 | memory |  | `.chip-teal` |
| `#4cc9d812` | 1 | memory |  | `.chip-teal` |
| `var(--violet)` | 7 | accent | evolution | `.chip-violet`, `.edge-badge`, `.evo-strip-l`, `.events li.evo-row` +3 |
| `#b69cff0d` | 2 | accent | evolution | `.evo-strip`, `.events li.evo-row` |
| `#b69cff` | 1 | accent | evolution | `:root` |
| `#b69cff55` | 1 | accent | evolution | `.chip-violet` |
| `#b69cff12` | 1 | accent | evolution | `.chip-violet` |
| `#2a2145` | 1 | accent | evolution | `.edge-badge` |
| `#b69cff88` | 1 | accent | evolution | `.edge-badge` |
| `#3a2d63` | 1 | accent | evolution | `.edge-badge:hover` |
| `#b69cff33` | 1 | accent | evolution | `.evo-strip` |
| `#b69cff44` | 1 | accent | evolution | `.cell.hl` |
| `var(--accent-d)` | 6 | accent @ 30-40% | filled primary buttons and toggles | `.btn-primary`, `.toast-ok`, `.toggle input:checked + .sw`, `.delta.big` +2 |
| `#1e6b4d` | 2 | accent @ 30-40% | filled primary buttons and toggles | `:root`, `.btn-story` |
| `#26825d` | 1 | accent @ 30-40% | filled primary buttons and toggles | `.btn-primary:hover:not(:disabled)` |
| `#2a8a64` | 1 | accent @ 30-40% | filled primary buttons and toggles | `.btn-story` |
| `var(--accent)` | 19 | auto (= accent) | see role table | `:focus-visible`, `.logo`, `.btn-primary`, `.pill.on` +15 |
| `var(--green)` | 10 | auto (= accent) | see role table | `.chip-green`, `.dial-opt.on-2`, `.tick.ok`, `.tbl-evo td.good b` +5 |
| `#58d6a00d` | 3 | auto (= accent) | see role table | `.delta.big`, `.reco`, `.mt-stat.is-accent` |
| `#58d6a0` | 2 | auto (= accent) | see role table | `:root` |
| `#58d6a012` | 2 | auto (= accent) | see role table | `.chip-green`, `.row.sel` |
| `#58d6a066` | 2 | auto (= accent) | see role table | `.btn-story`, `0%` |
| `#58d6a000` | 2 | auto (= accent) | see role table | `70%`, `100%` |
| `#58d6a055` | 1 | auto (= accent) | see role table | `.chip-green` |
| `#58d6a01a` | 1 | auto (= accent) | see role table | `.pill.on` |
| `#58d6a026` | 1 | auto (= accent) | see role table | `.step.ok .mark` |
| `#58d6a033` | 1 | auto (= accent) | see role table | `.rt-side.picked` |
| `#58d6a014` | 1 | auto (= accent) | see role table | `.mt-node.is-hl rect` |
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
