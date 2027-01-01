# Interface system: Mycelium next

## Intent
Who: an owner of a 5–50 person business (restaurant group, repair shop, distributor), on a phone between customers or a laptop at night. What they must do: say yes or no to drafted work, and trust that the yes is right. Feel: a calm ledger that is sure of itself because it shows its working.

## Domain
Ledger, receipt, source row, thread, payslip, helper, trust step, split. Time: past / today / ahead.

## Signature
**The thread.** One 2 px amber line. On Past it connects source rows to what they became. On Today it marks the decision you are on. On Ahead it is the time axis: solid for recorded past, dashed after "today" for simulated tracks. On Team it is the org structure and forks at a split. It never appears as decoration; if there is no real event, there is no line.

## Defaults rejected
| Default | Instead |
|---|---|
| Stat tiles row at the top | One sentence with the number in it |
| Sidebar with feature names | 4 places named by time and who: Past, Today, Ahead, Team |
| Cards grid for helpers | Rows on a branching thread |
| Node graph for the team | The list is the map (see direction.md #2) |
| Toast "Success!" | The row changes in place and says what happened, with Undo |

## Depth
Borders-only. Hairlines for dividers, `--line-control` for controls. No shadows except the detail panel on phone-width overlay (none on desktop: it sits beside, not above).

## Tokens
See `DESIGN.md` and `ui/src/next/styles/tokens.css`. Spacing 4 px base. Radii 6/8/10 (squircle 11/15/18).

## Patterns
- Page header: title (wide) + badge + the one action. Nothing else.
- List + detail: list 360–440 px, detail fills the rest, own URL.
- Amounts: right aligned, tabular, currency written.
- Empty states: one dry line + the one thing that would fill it.

## Empty areas over 96 px (log)
- Rewind: 96 px above the total on desktop during playback, so the number lands in the same place it will rest. Removed after playback.
