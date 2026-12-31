import { useState, useRef, useEffect } from "react";
import { api } from "../api";
import type { BusinessRequest, Understanding } from "../customStore";

type Choice = Understanding["suggestions"][number] & { selected: boolean; open?: boolean };
export type Plan = Omit<Understanding, "suggestions"> & { suggestions: Choice[] };

export function selectedRequests(plan: Plan | null): BusinessRequest[] {
  return plan?.suggestions.filter(s => s.selected).map(({queue, action, evidence, metric, context, method}) =>
    ({queue: queue.trim(), action: action.trim(), evidence, metric: metric.trim(), context: context.trim(), method})) ?? [];
}

// Problems the dated-list check can measure straight away.
const DATED = ["Suppliers", "Delivery", "Deadlines", "Getting paid"];
const openCheck = () => {
  const check = document.getElementById("ob-check") as HTMLDetailsElement | null;
  if (check) { check.open = true; check.scrollIntoView({ block: "start" }); check.querySelector("summary")?.focus({ preventScroll: true }); }
};
const list = (names: string[]) => names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names.at(-1);

export function BusinessBrief({description, onChange, plan, setPlan, editing, locked, examples, onExample}: {
  description: string; onChange: (text: string) => void; plan: Plan | null;
  setPlan: (plan: Plan | null) => void; editing: boolean; locked: boolean;
  examples: { title: string }[]; onExample: (i: number) => string | null;
}) {
  const latest = useRef(0);
  useEffect(() => () => { latest.current = -1; }, []);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const analyze = async (text: string) => {
    const mine = ++latest.current;
    setLoading(true);
    setError("");
    try {
      const result = await api.custom.understand(text.trim());
      const first = (s: {queue: string}) => Number(s.queue === result.start_here?.queue);
      if (mine === latest.current) setPlan({...result, suggestions: result.suggestions.map(s => ({...s, selected: true})).sort((a, b) => first(b) - first(a))});
    } catch {
      if (mine === latest.current) setError("Could not read that. Check your connection and try again.");
    } finally {
      if (mine === latest.current) setLoading(false);
    }
  };
  const change = (i: number, patch: Partial<Choice>) => {
    if (plan) setPlan({...plan, suggestions: plan.suggestions.map((s, index) => i === index ? {...s, ...patch} : s)});
  };
  // The owner's own words become a job as they are. The excerpt must come from the description.
  const keep = (words: string) => {
    if (!plan) return;
    const evidence = (words || description.trim().split(/(?<=[.!?])\s+/)[0]).slice(0, 300);
    setPlan({...plan, unplaced: plan.unplaced.filter(w => w !== words), suggestions: [...plan.suggestions, {
      queue: words ? "Needs a look" : "", evidence, method: "owner", context: "", selected: true, open: !words,
      action: words ? `Write down the last time this happened: “${words.slice(0, 300)}”. Note who noticed and who could fix it.` : "",
      metric: "How often = times it happened this week", question: "Who deals with this today?"}]});
  };
  const found = plan?.suggestions.filter(s => s.method !== "owner").length ?? 0;
  return <section className="ob-brief">
    <label className="ob-ask" htmlFor="ob-brief">{editing ? "Your business, in your words" : "Tell us like you’d tell a friend"}</label>
    {locked && <p className="ob-sub">Your first jobs quote this text, so it stays as it is. Add new work below.</p>}
    <textarea id="ob-brief" className="ob-input" rows={4} maxLength={2400} value={description} readOnly={locked}
      placeholder="I run a bakery. My flour supplier is always late so we run out of bread flour, and cafes pay me late."
      onChange={e => {latest.current++; onChange(e.target.value); setPlan(null); setError(""); setLoading(false);}} />
    {!editing && !plan && <button type="button" className="ob-btn ob-btn-primary ob-find" onClick={() => analyze(description)} disabled={loading || !description.trim()}>
      {loading ? "Reading…" : "Find my problems"}</button>}
    {!editing && !plan && <div className="ob-examples"><span>Or try</span>{examples.map((eg, i) =>
      <button className="ob-btn ob-btn-sm" type="button" key={eg.title} disabled={loading}
        onClick={() => { const text = onExample(i); if (text) void analyze(text); }}>{eg.title}</button>)}</div>}
    {error && <div role="alert" className="ob-err">{error}</div>}
    {plan && <>
      <div className="ob-lead" role="status">
        <h2>{plan.start_here ? `Look at ${plan.start_here.queue} first`
          : found ? `${found} ${found === 1 ? "problem" : "problems"} found` : "No problem found yet"}</h2>
        <p>{plan.start_here ? `Fixing it may also help with ${list(plan.start_here.may_affect)}.`
          : found ? "Untick anything that is wrong." : plan.unplaced.length ? "But this sounds like one:" : "Say one thing that often goes wrong, or add it yourself."}</p>
      </div>
      {!!plan.links.length && <ul className="ob-links-map" aria-label="How these connect">{plan.links.map(l => <li key={l.source + l.target}>
        <strong>{l.source} → {l.target}</strong> <span>{l.basis === "stated" ? "You said this" : "Worth checking"}</span>
        <p>{l.check}</p></li>)}</ul>}
      {plan.suggestions.map((s,i) => <div className="ob-choice" key={i} data-selected={s.selected}>
        <label className="ob-brief-line">
          <input type="checkbox" checked={s.selected} onChange={e=>change(i,{selected:e.target.checked})} />
          <strong>{s.queue || "Your own job"}</strong>
        </label>
        <blockquote>“{s.evidence}”</blockquote>
        {s.selected && <>
          {s.action && <p><b>First job:</b> {s.action}</p>}
          {DATED.includes(s.queue) && <button type="button" className="ob-link" onClick={openCheck}>Have the list already? Check it now</button>}
          <details open={s.open}><summary>Change this</summary><div className="ob-fields">
            <label>Team name<input required className="ob-input" maxLength={60} value={s.queue} onChange={e=>change(i,{queue:e.target.value, open:true})}/></label>
            <label>First job<textarea required className="ob-input" rows={3} maxLength={500} value={s.action} onChange={e=>change(i,{action:e.target.value, open:true})}/></label>
            <label>How to tell it is getting better<textarea required className="ob-input" rows={2} maxLength={200} value={s.metric} onChange={e=>change(i,{metric:e.target.value, open:true})}/></label>
            <label>{s.question}<input className="ob-input" placeholder="Optional note" maxLength={300} value={s.context} onChange={e=>change(i,{context:e.target.value, open:true})}/></label>
          </div></details>
        </>}
      </div>)}
      {plan.unplaced.map(words => <div className="ob-unplaced" key={words}>
        <p>“{words}” <b>We don’t know which team this needs.</b></p>
        <button type="button" className="ob-btn ob-btn-sm" onClick={() => keep(words)}>Add it as I wrote it</button>
      </div>)}
      {!!plan.questions.length && <p className="ob-sub">{plan.questions.join(" ")}</p>}
      {plan.suggestions.length < 12 && <button type="button" className="ob-link" onClick={() => keep("")}>+ Missed something? Add it yourself</button>}
    </>}
  </section>;
}
