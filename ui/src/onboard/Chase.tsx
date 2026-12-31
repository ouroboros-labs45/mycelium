import { useState } from "react";
import type { CaseReport, Overdue } from "../customStore";

export const money = (n: number, currency: string) =>
  (currency.length > 1 ? currency + " " : currency) + n.toLocaleString(currency === "₹" ? "en-IN" : "en-US", { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 });
const day = (iso: string) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const days = (n: number) => `${n} ${n === 1 ? "day" : "days"}`;
const PAID = /paid|payment|status/i, SUPPLIER = /supplier|vendor/i;

/** Words the owner can send as they are. The app never sends them. */
function reminder(o: Overdue, r: CaseReport) {
  const thing = (r.columns?.case ?? "").replace(/\b(no|number|id|ref)\b\.?/i, "").trim().toLowerCase() || "order";
  const list = o.items.map(i => `- ${thing === "each row" ? "" : thing + " "}${i.case}, due ${day(i.due)}${i.amount === null ? "" : ", " + money(i.amount, r.currency)}`);
  if (o.count > o.items.length) list.push(`- and ${o.count - o.items.length} more`);
  const paying = r.overdue_amount !== null && !SUPPLIER.test(r.columns?.who ?? "") && PAID.test(r.columns?.done ?? "");
  return paying
    ? `Hi ${o.name}, a quick reminder that ${o.count === 1 ? "this is" : "these are"} now past the due date:\n${list.join("\n")}\n${o.amount !== null && o.count > 1 ? `Total: ${money(o.amount, r.currency)}\n` : ""}Could you tell me which day you will pay? If you have already paid, please ignore this. Thank you.`
    : `Hi ${o.name}, ${o.count === 1 ? "this is" : "these are"} past the date we agreed:\n${list.join("\n")}\nCould you tell me the new date? Thank you.`;
}

type Before = { at: string; count: number; amount: number | null };
const KEPT = "mycelium_overdue_v1";
const kept = (): Record<string, Before> => { try { return JSON.parse(localStorage.getItem(KEPT) ?? "{}"); } catch { return {}; } };

/** The total from last time, for a list with the same headings. Only the total and its date are kept, in this browser. */
function SinceLastTime({ report: r }: { report: CaseReport }) {
  const list = JSON.stringify([r.columns?.who, r.columns?.amount, r.columns?.due, r.columns?.done, r.currency]);
  const [before] = useState(() => kept()[list]), [saved, setSaved] = useState("");
  const cash = r.overdue_amount !== null || !!before?.amount, was = before && (cash ? before.amount ?? (before.count ? null : 0) : before.count);
  const now = cash ? r.overdue_amount ?? 0 : r.overdue_count;
  const say = (n: number) => cash ? money(n, r.currency) : `${n} late`;
  const save = () => { try { localStorage.setItem(KEPT, JSON.stringify({ ...kept(), [list]: { at: new Date().toISOString(), count: r.overdue_count, amount: r.overdue_amount } }));
    setSaved("Remembered in this browser: only the total and today’s date."); } catch { setSaved("This browser could not save it."); } };
  if (!before && !r.overdue_count) return null;
  return <div className="ob-since">
    {before && was !== null && was !== undefined && <p><b>{now < was ? "Less is overdue." : now > was ? "More is overdue." : "No change."}</b> {new Date(before.at).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}: {say(was)}. Now: {say(now)}.</p>}
    {!saved && <button type="button" className="ob-link" onClick={save}>{before ? "Remember today’s total instead" : "Remember today’s total to compare next time"}</button>}
    <span role="status">{saved}</span>
  </div>;
}

/** Everything past its date and still open: how much, who first, and the message to send them. */
export function Chase({ report: r, added, onAdd }: { report: CaseReport; added: boolean; onAdd: (team: string, request: string) => void }) {
  const [copied, setCopied] = useState("");
  const [first] = r.overdue;
  if (!first) return r.steps.length === 1 ? <SinceLastTime report={r} /> : null;
  const who = r.columns?.who ?? "", total = r.overdue_amount;
  const size = (o: Overdue) => o.amount !== null ? money(o.amount, r.currency) : `${o.count} late`;
  const usual = (name: string) => r.who.find(w => w.name.toLowerCase() === name.toLowerCase() && w.finished >= 3)?.typical_days;
  const team = SUPPLIER.test(who) ? "Suppliers" : total !== null && PAID.test(r.columns?.done ?? "") ? "Getting paid" : who || "Late items";
  const text = reminder(first, r);
  const copy = async () => { try { await navigator.clipboard.writeText(text); setCopied("Copied. Paste it into a message."); } catch { setCopied("Select the text and copy it."); } };
  return <section className="ob-chase" aria-label="Late and still open">
    <div role="status" className="ob-lead">
      <h2>{total !== null ? `${r.no_amount ? "At least " : ""}${money(total, r.currency)} is overdue` : `${r.overdue_count} still open and late`}</h2>
      <p>Start with {first.name}: {size(first)}{first.amount !== null && first.count > 1 ? ` across ${first.count}` : ""}, waiting up to {days(first.days)}.
        {r.no_amount > 0 && ` ${r.no_amount} ${r.no_amount === 1 ? "has" : "have"} no amount, so the real total is higher.`}</p>
    </div>
    <table><caption>Who to chase first</caption>
      <thead><tr><th scope="col">{who || "Name"}</th><th scope="col">{total !== null ? "Overdue" : "Late"}</th><th scope="col">Oldest</th></tr></thead>
      <tbody>{r.overdue.map(o => <tr key={o.name}><th scope="row">{o.name}</th><td>{size(o)}{o.amount !== null && o.count > 1 && ` (${o.count})`}</td>
        <td>{days(o.days)}{usual(o.name) ? `, usually late by ${days(usual(o.name)!)}` : ""}</td></tr>)}</tbody></table>
    <SinceLastTime report={r} />
    <details className="ob-remind"><summary>Write a reminder to {first.name}</summary>
      <textarea aria-label={`Reminder to ${first.name}`} className="ob-textarea" readOnly rows={text.split("\n").length + 2} value={text} onFocus={e => e.target.select()} />
      <button type="button" className="ob-btn ob-btn-sm" onClick={copy}>Copy</button> <span role="status">{copied || "You send it. Mycelium doesn’t."}</span>
    </details>
    <button type="button" className="ob-btn ob-btn-primary" disabled={added} onClick={() => onAdd(team,
      `${total !== null && team === "Getting paid" ? "Ask" : "Chase"} ${first.name} about ${first.count === 1 ? first.items[0].case : `${first.count} late items`}${first.amount !== null ? ` (${money(first.amount, r.currency)})` : ""}. Get a date and write it down.`)}>
      {added ? "Added to your jobs" : `Add a job: chase ${first.name}`}</button>
  </section>;
}
