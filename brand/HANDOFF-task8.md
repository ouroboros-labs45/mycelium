# Handoff to the build lead (task 8): re-skin the glass box with the brand tokens

From the creative lead (task 15). This changes styling only. No backend changes, and no copy changes beyond what's listed.

## What to take
- `brand/tokens/fonts.css` + `brand/tokens/tokens.css`. Link fonts.css first. Fonts live in `brand/fonts/` (OFL; the licences sit next to them).
  Copy both files and the fonts into `ui/` (e.g. `ui/src/brand/`) or import them from a shared path.
- `brand/tokens/inventory.md`: the **role → token table** for all 82 coloured rules in `ui/src/styles.css`. The role decides the token, not the old hue.
  Rows marked *my call* are suggestions; everything else is decided.
- Don't edit the generated files by hand: the source is `tokens.json`; run `node brand/tokens/build.mjs` (it also runs WCAG checks, see `contrast.md`).

## The colour rules in one breath
- **Lime (`--my-auto` / `--my-accent`) means only one thing: the AI acted on its own.** It's also used for the brand mark and for evolution (split/federate). Never for "selected", "ok" or generic success.
- Saffron (`--my-human`): waits for the owner (Approve, pending, dial on approve/suggest).
- Chili (`--my-redline`): red lines and real errors. **Reject is not an error**: neutral outline.
- Mist (`--my-memory`): memory, evidence, links, cross-cell reads.
- Forecast bands and score bars are neutral (text-2 on soil-600).

## Component changes the table needs (small)
1. **Approve** shares `.btn-primary` with reconcile/convene: give it its own `.btn-approve` (human). Other primaries become bone buttons.
2. `.chip-green` → `auto` only where the AI actually did something; otherwise `text-2`. Needs a prop or second class.
3. Hibernate needs its own class (text-3), separate from the evolution violet → accent mapping.

## Type
- Display: Instrument Serif, **24 px and up only** (page title, big numbers). UI: Geist. Numbers, ids, code: Geist Mono with `font-feature-settings: var(--my-features-numbers)` (tabular).
- Right-align money and counts in tables.

## When it's done
Run `scripts/record-demos.sh` again so `out/rec/*.png` and the demo MP4s use the new skin. The creative lead's decks and videos pull
these screenshots (`brand/deck/img/`), so ping task 15 via Pip and we'll re-shoot.

## A copy fix spotted on the way
`docs/pitch-story.md:19` says the procurement cell splits into "chicken and mutton specialists". The code
(`backend/mycelium/domain/procurement.py:10-14`) and `docs/demo-script.md:23` split it into **meat** and **staples**. The pitch decks use meat + staples.

## In-app strings that overclaim (from friend-a's deck review, 23 Dec)
- "Raising a dispute recovers it in the next settlement" → disputes go to a simulated outbox; e.g. "Raising a dispute asks the platform to credit it in the next settlement."
- "start at SUGGEST and earn autonomy back" → no rule raises a dial; only the owner does. E.g. "start at SUGGEST; the owner turns the dial up."
- The recorder caption for the split says "7 conditions" while the panel shows 8 of 8 checks: align them (`ui/scripts/record-demo.mjs:28,38`).
- For the brand re-edits, a re-record **without** the burned-in caption (`caption()` in record-demo.mjs) would be cleanest; e.g. a `--no-captions` flag.
