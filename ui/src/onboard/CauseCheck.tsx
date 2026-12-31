import { useRef, useState } from "react";
import { api } from "../api";
import type { CaseReport } from "../customStore";

// Invented furniture jobs. Each digit is how many days late that step finished.
const STEPS = ["Supplier parts", "Production", "Dispatch", "Payment"];
const LATE = ["0000", "5556", "0001", "4455", "0000", "6667", "0010", "3334", "0000", "0002", "7778", "0000",
  "5545", "0000", "0100", "4456", "0000", "6677", "0001", "0000", "3355", "0000", "5566", "0002", "0000", "4445"];
const day = (n: number) => new Date(Date.UTC(2026, 8, 1 + n)).toISOString().slice(0, 10);
const SAMPLE = ["case,step,due,done", ...LATE.flatMap((late, i) => STEPS.map((step, k) =>
  [`Job ${101 + i}`, step, day(i * 2 + k * 9), day(i * 2 + k * 9 + Number(late[k]))].join(",")))].join("\n");
const VERDICT = { follows: "Follows", "no clear link": "No clear link", "not enough records": "Too few cases" };
const outOf = ([late, n]: [number, number]) => n ? `${late} of ${n}` : "none";

export function CauseCheck({ onAdd }: { onAdd: (team: string, request: string) => void }) {
  const [csv, setCsv] = useState(""), [report, setReport] = useState<CaseReport | null>(null);
  const [error, setError] = useState(""), [busy, setBusy] = useState(false), [added, setAdded] = useState(false);
  const asked = useRef(0);
  const change = (text: string) => { asked.current++; setCsv(text); setReport(null); setError(""); setAdded(false); setBusy(false); };
  const check = async () => {
    const mine = ++asked.current;
    setBusy(true); setError("");
    try {
      const result = await api.custom.trace(csv);
      if (mine === asked.current) setReport(result);
    } catch {
      if (mine === asked.current) setError("Could not check these records. Use up to 48,000 characters and try again.");
    } finally {
      if (mine === asked.current) setBusy(false);
    }
  };
  const most = Math.max(1, ...(report?.steps.map(s => s.days_added) ?? []));
  const step = report?.steps.find(s => s.step === report.first_step);
  return <details className="ob-check-records"><summary>Find where delays start, using dated records</summary>
    <p className="ob-sub">One row per step of each order, job or booking. Leave “done” blank if it is still open. Use fictional or redacted details. The records are checked once and not saved.</p>
    <div className="ob-samples">
      <button type="button" className="ob-btn ob-btn-sm" onClick={() => change(SAMPLE)}>Use invented example</button>
      <label className="ob-btn ob-btn-sm" style={{ cursor: "pointer" }}>Upload .csv
        <input type="file" accept=".csv,text/csv" style={{ display: "none" }} onChange={async e => {
          const file = e.target.files?.[0]; e.target.value = ""; if (!file) return;
          if (file.size > 48_000) { change(""); setError("Choose a file under 48 KB."); return; }
          try { change(await file.text()); } catch { setError("Cannot read this file."); }
        }} /></label>
    </div>
    <label className="ob-label" htmlFor="ob-log">Dated steps (CSV)</label>
    <textarea id="ob-log" className="ob-textarea" rows={6} maxLength={48_000} spellCheck={false} value={csv}
      placeholder={"case,step,due,done\nJob 101,Supplier parts,2026-09-01,2026-09-06"} onChange={e => change(e.target.value)} />
    <button type="button" className="ob-btn ob-btn-primary" disabled={busy || !csv.trim()} onClick={check}>{busy ? "Checking…" : "Find where delays start"}</button>
    {error && <div role="alert" className="ob-err">{error}</div>}
    {!!report?.errors.length && <div role="alert" className="ob-err">{report.errors.map(e => <div key={e}>{e}</div>)}</div>}
    {report && !report.errors.length && <div className="ob-trace">
      <div role="status">
        <h3>{report.first_step ? `Start with ${report.first_step}` : "No clear starting point"}</h3>
        <p>{report.message}</p>
      </div>
      {report.first_step && report.most_often_late && report.most_often_late !== report.first_step &&
        <p><b>{report.most_often_late}</b> is late most often, but more of the final delay enters earlier.</p>}
      <table><caption>{report.cases} finished cases · {report.finished_late} ended late{report.open_rows ? ` · ${report.open_rows} open steps not counted` : ""}</caption>
        <thead><tr><th scope="col">Step</th><th scope="col">Late</th><th scope="col">Days added and never recovered</th></tr></thead>
        <tbody>{report.steps.map(s => <tr key={s.step}><th scope="row">{s.step}</th><td>{outOf([s.late, s.cases])}</td>
          <td><i style={{ width: `${s.days_added / most * 60}%` }} aria-hidden="true" /> {s.days_added}</td></tr>)}</tbody></table>
      {!!report.handoffs.length && <table><caption>Does lateness carry to the next step?</caption>
        <thead><tr><th scope="col">Handoff</th><th scope="col">Late after a late step</th><th scope="col">Late after an on-time step</th><th scope="col">Result</th></tr></thead>
        <tbody>{report.handoffs.map(h => <tr key={h.source + "→" + h.target}><th scope="row">{h.source} → {h.target}</th>
          <td>{outOf(h.late_after_late)}</td><td>{outOf(h.late_after_on_time)}</td><td>{VERDICT[h.verdict]}</td></tr>)}</tbody></table>}
      <p className="ob-sub">This shows where delay enters, not why. One shared cause, such as a busy week, can make two steps late together.</p>
      {step && <button type="button" className="ob-btn" disabled={added} onClick={() => {
        onAdd(step.step, `Review the ${step.started} late cases where delay started at ${step.step}. Record why each one slipped and agree one fix to test.`);
        setAdded(true);
      }}>{added ? "Review added to the paperwork below" : `Add a ${step.step} review`}</button>}
    </div>}
  </details>;
}
