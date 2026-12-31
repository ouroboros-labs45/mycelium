import { useState } from "react";
import { loadCustom, updateCustomMeta } from "./customStore";
import { plainText } from "./plain";
import type { DecisionRecord } from "./types";

const keyOf = (d: DecisionRecord) => `${d.proposed_action.params.queue}\n${d.proposed_action.params.action}`;

/** Jobs the owner approved. Ticking one off, and what they found, stays in this browser. */
export function Doing({ companyId, decisions }: { companyId: string; decisions: DecisionRecord[] }) {
  const [done, setDone] = useState(() => loadCustom(companyId)?.done ?? {});
  const [open, setOpen] = useState<string | null>(null), [note, setNote] = useState("");
  const jobs = decisions.filter(d => d.capability === "work.review" && d.approval_status === "approved").reverse();
  if (!jobs.length) return null;
  const save = (next: typeof done) => { setDone(next); updateCustomMeta(companyId, { done: next }); setOpen(null); setNote(""); };
  const left = jobs.filter(d => !done[keyOf(d)]).length;
  return <section className="card needs" aria-label="Jobs you approved">
    <header className="card-h"><div className="card-h-l">
      <h2>{left ? `To do (${left})` : "All done"}</h2>
      <span className="card-sub">{left ? "You said yes to these. Tick one off when it is finished." : "Every job you approved is finished."}</span>
    </div></header>
    <ul className="needs-list">{jobs.map(d => {
      const key = keyOf(d), finished = done[key];
      const metric = (d.proposed_action.params.brief as { metric?: string } | undefined)?.metric;
      return <li key={d.id} className="needs-row doing-row" data-done={!!finished}>
        <div className="needs-main">
          <span className="needs-cap">{String(d.proposed_action.params.queue)}</span>
          <span className="needs-meta">{plainText(String(d.proposed_action.params.action))}</span>
          {finished ? <span className="needs-meta"><b>Done {new Date(finished.at).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}.</b> {finished.note}</span>
            : metric && <span className="needs-sub">Getting better when: {metric}</span>}
        </div>
        {finished ? <button type="button" className="btn btn-ghost" onClick={() => { const { [key]: _, ...rest } = done; save(rest); }}>Undo</button>
          : open !== key ? <button type="button" className="btn btn-primary" onClick={() => { setOpen(key); setNote(""); }}>Mark done</button>
          : <form className="doing-form" onSubmit={e => { e.preventDefault(); save({ ...done, [key]: { note: note.trim(), at: new Date().toISOString() } }); }}>
              <label>What did you find? (optional)
                <input autoFocus maxLength={300} value={note} onChange={e => setNote(e.target.value)} placeholder="Sri Mills was late 5 times out of 6" /></label>
              <span className="actions"><button className="btn btn-primary">Save</button>
                <button type="button" className="btn btn-ghost" onClick={() => setOpen(null)}>Cancel</button></span>
            </form>}
      </li>;
    })}</ul>
  </section>;
}
