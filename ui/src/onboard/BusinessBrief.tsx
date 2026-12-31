import { useState, useRef, useEffect } from "react";
import { api } from "../api";
import type { BusinessRequest, Understanding } from "../customStore";

type Choice = Understanding["suggestions"][number] & { selected: boolean };
export type Plan = Omit<Understanding, "suggestions"> & { suggestions: Choice[] };

export function selectedRequests(plan: Plan | null): BusinessRequest[] {
  return plan?.suggestions.filter(s => s.selected).map(({queue, action, evidence, metric, context, method}) =>
    ({queue: queue.trim(), action: action.trim(), evidence, metric: metric.trim(), context: context.trim(), method})) ?? [];
}

export function BusinessBrief({description, onChange, plan, setPlan, editing, locked}: {
  description: string; onChange: (text: string) => void; plan: Plan | null;
  setPlan: (plan: Plan | null) => void; editing: boolean; locked: boolean;
}) {
  const current = useRef(true);
  useEffect(() => { current.current = true; return () => { current.current = false; }; }, []);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const analyze = async () => {
    setLoading(true);
    setError("");
    try {
      const result = await api.custom.understand(description.trim());
      if (current.current) setPlan({...result, suggestions: result.suggestions.map(s => ({...s, selected: false}))});
    } catch {
      setError("Could not read this description. Try again or add your own request below.");
    } finally {
      setLoading(false);
    }
  };
  const change = (i: number, patch: Partial<Choice>) => {
    if (plan) setPlan({...plan, suggestions: plan.suggestions.map((s, index) => i === index ? {...s, ...patch} : s)});
  };
  const counts = plan?.observations.filter(o => o.count !== null) ?? [];
  const excerpts = plan?.observations.filter(o => o.count === null) ?? [];
  return <section className="ob-brief" aria-labelledby="brief-title">
    <h2 id="brief-title"><label htmlFor="ob-brief">Describe your business</label></h2>
    <p className="ob-sub">{locked ? "This original description is linked to your first requests. Add new work below."
      : "What do you do, who do you serve and where does work get stuck? Use fictional or redacted details."}</p>
    <textarea id="ob-brief" className="ob-input" rows={3} maxLength={2400} value={description} readOnly={locked || loading}
      placeholder="We repair industrial pumps for factories. Suppliers deliver late and we keep running out of parts."
      onChange={e => {onChange(e.target.value); setPlan(null); setError("");}} />
    {!editing && !plan && <div className="ob-brief-line">
      <button type="button" className="ob-btn ob-btn-primary" onClick={analyze} disabled={loading || !description.trim()}>
        {loading ? "Reading…" : "Suggest a team"}</button>
      <span>Optional · You choose which requests to include.</span>
    </div>}
    {error && <div role="alert" className="ob-err">{error}</div>}
    {plan && <>
      <div className="ob-brief-line" role="status"><strong>From your description</strong>
        <span>{plan.suggestions.length} suggestions · {selectedRequests(plan).length} selected</span></div>
      {!!counts.length && <div className="ob-counts">{counts.map((o,i) => <span key={i}>{o.evidence}</span>)}</div>}
      {!!excerpts.length && <details><summary>Review source excerpts</summary>
        {excerpts.map(o => <p key={o.category}><b>{o.category}</b> · {o.evidence}</p>)}</details>}
      {!!plan.questions.length && <div className="ob-clarify"><b>Still unclear</b>
        <p>{plan.questions.join(" ")}</p></div>}
      {!!plan.links.length && <div className="ob-links-map">
        <h3>How these may connect</h3>
        {plan.start_here && <p><b>Look at {plan.start_here.queue} first.</b> It may feed {plan.start_here.may_affect.join(", ")}.</p>}
        <ul>{plan.links.map(l => <li key={l.source + l.target}>
          <strong>{l.source} → {l.target}</strong>
          <span>{l.basis === "stated" ? "You said this" : "Worth checking"}</span>
          <p>{l.basis === "stated" ? `“${l.evidence}” ` : ""}{l.check}</p>
        </li>)}</ul>
        <small>These are questions to check, not proven causes.</small>
      </div>}
      <p className="ob-sub">Edit the description to start over. {plan.suggestions.length
        ? "Select a suggestion to edit the team, action and measure. Each request will wait for your review."
        : "Add a request in your own words below. Any team name works."}</p>
      {plan.suggestions.map((s,i) => <div className="ob-choice" key={i} data-selected={s.selected}>
        <label className="ob-brief-line">
          <input type="checkbox" checked={s.selected} onChange={e=>change(i,{selected:e.target.checked})} />
          <strong>{s.queue || "Unnamed team"}</strong>
          <span>{s.method === "owner" ? "Your stated problem" : s.method === "similarity" ? "Similar wording · MiniLM" : "Phrase match"}</span>
        </label>
        <blockquote>“{s.evidence}”</blockquote>
        {!s.selected ? <p>{s.action}</p> : <div className="ob-fields">
          <label>Team name<input required className="ob-input" maxLength={60} value={s.queue} onChange={e=>change(i,{queue:e.target.value})}/></label>
          <label>Review request<textarea required className="ob-input" rows={2} maxLength={500} value={s.action} onChange={e=>change(i,{action:e.target.value})}/></label>
          <label>Suggested measure<textarea required className="ob-input" rows={2} maxLength={200} value={s.metric} onChange={e=>change(i,{metric:e.target.value})}/></label>
          <label>{s.question}<input className="ob-input" placeholder="Optional owner note" maxLength={300} value={s.context} onChange={e=>change(i,{context:e.target.value})}/></label>
        </div>}
      </div>)}
      <small>English · {plan.engine} · Suggestions can be wrong. Measures are definitions only.</small>
      {!!selectedRequests(plan).length && <a href="#ob-submit">Continue to team creation ↓</a>}
    </>}
  </section>;
}
