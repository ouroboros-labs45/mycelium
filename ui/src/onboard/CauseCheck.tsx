import { useRef, useState } from "react";
import { api } from "../api";
import type { CaseReport } from "../customStore";
import { Chase } from "./Chase";
import { WhereTimeGoes } from "./WhereTimeGoes";

// Invented lists. The first is what a bakery might keep, the second has dates for every step of a job.
const ORDERS = `Order no,Supplier,Promised,Arrived
101,Sri Mills,03/09/2026,07/09/2026
102,Sri Mills,10/09/2026,15/09/2026
103,City Dairy,09/09/2026,09/09/2026
104,Sri Mills,17/09/2026,17/09/2026
105,City Dairy,01/10/2026,30/09/2026
106,Sri Mills,03/10/2026,09/10/2026
107,Sri Mills,10/10/2026,12/10/2026
108,Sri Mills,17/10/2026,20/10/2026
109,City Dairy,17/10/2026,17/10/2026`;
const ago = (n: number) => new Date(Date.now() - n * 864e5).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
// Bill, customer, amount, days since it was due, days late when paid (blank: not paid yet).
const BILLS = ["Bill no,Customer,Amount (₹),Due,Paid on", ...([[201, "Cafe Rosa", 18400, 41, null], [202, "Blue Door", 6200, 38, 2], [203, "Hill School", 9000, 33, 0],
  [204, "Cafe Rosa", 7600, 72, 16], [205, "Cafe Rosa", 8100, 64, 12], [206, "Blue Door", 5400, 9, null], [207, "Cafe Rosa", 7900, 55, 14],
  [208, "Cafe Rosa", 5600, 12, null], [209, "Hill School", 9000, -14, null]] as [number, string, number, number, number | null][])
  .map(([no, who, amount, due, late]) => [no, who, amount, ago(due), late === null ? "" : ago(due - late)].join(","))].join("\n");
// Days from order to parts, to made, to delivered, to paid. The last four jobs are still open.
const TRACKER = ["Job,Customer,Ordered,Parts in,Made,Delivered,Paid", ...[[7, 3, 1, 21], [6, 2, 2, 18], [9, 3, 1, 27], [5, 4, 3, 16], [8, 2, 1, 24], [6, 3, 2, 30], [7, 2, 2, 19], [8, 3, 1, 22],
  [6, 3, 2], [7, 2], [8]].map((gaps, i) => {
    let left = 118 - i * 9;
    const dates = [ago(left), ...gaps.map(g => ago(left -= g))];
    return [`Job ${301 + i}`, ["Hill School", "Oak College", "Bay Library"][i % 3], ...dates, ...Array(5 - dates.length).fill("")].join(",");
  })].join("\n");
const STEPS = ["Supplier parts", "Production", "Dispatch", "Payment"];
const LATE = ["0000", "5556", "0001", "4455", "0000", "6667", "0010", "3334", "0000", "0002", "7778", "0000",
  "5545", "0000", "0100", "4456", "0000", "6677", "0001", "0000", "3355", "0000", "5566", "0002", "0000", "4445"];
const day = (n: number) => new Date(Date.UTC(2026, 8, 1 + n)).toISOString().slice(0, 10);
const JOBS = ["Job,Step,Due,Done", ...LATE.flatMap((late, i) => STEPS.map((step, k) =>
  [`Job ${101 + i}`, step, day(i * 2 + k * 9), day(i * 2 + k * 9 + Number(late[k]))].join(",")))].join("\n");
const VERDICT = { follows: "Follows", "no clear link": "No clear link", "not enough records": "Too few cases" };
const outOf = ([late, n]: [number, number]) => n ? `${late} of ${n}` : "none";
const days = (n: number | null) => n === null ? "" : `${n} ${n === 1 ? "day" : "days"}`;
const month = (key: string) => new Date(key + "-01T00:00:00Z").toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });

const localDay = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };

type Order = "auto" | "day first" | "month first";

export function CauseCheck({ onAdd }: { onAdd: (team: string, request: string) => void }) {
  const [csv, setCsv] = useState(""), [report, setReport] = useState<CaseReport | null>(null);
  const [error, setError] = useState(""), [busy, setBusy] = useState(false), [added, setAdded] = useState(false);
  const asked = useRef(0);
  const change = (text: string) => { asked.current++; setCsv(text); setReport(null); setError(""); setAdded(false); setBusy(false); };
  const check = async (text: string, dates: Order = "auto") => {
    const mine = ++asked.current;
    setBusy(true); setError(""); setAdded(false);
    try {
      const result = await api.custom.trace(text, dates, localDay());
      if (mine === asked.current) setReport(result);
    } catch {
      if (mine === asked.current) setError("Could not check this list. Use up to 48,000 characters and try again.");
    } finally {
      if (mine === asked.current) setBusy(false);
    }
  };
  const example = (text: string) => { change(text); void check(text); };
  const most = Math.max(1, ...(report?.steps.map(s => s.days_added) ?? []));
  const step = report?.steps.find(s => s.step === report.first_step);
  const single = report?.steps.length === 1;
  const worst = report?.who.find(w => w.finished >= 3 && w.on_time < w.finished);
  const add = (team: string, request: string) => { onAdd(team, request); setAdded(true); };
  const c = report?.columns;
  const onTime = report && (report.cases ? `${report.cases - report.finished_late} of ${report.cases} on time` : "Nothing late yet");
  const habits = report && <>
    {!!report.who.length && <table><caption>{c?.who}, worst first</caption>
      <thead><tr><th scope="col">Name</th><th scope="col">On time</th><th scope="col">Usually late by</th></tr></thead>
      <tbody>{report.who.map(w => <tr key={w.name}><th scope="row">{w.name}</th><td>{w.on_time} of {w.finished}</td>
        <td>{days(w.typical_days) || "Never late"}{w.finished < 3 && " (too few to judge)"}</td></tr>)}</tbody></table>}
    {report.months.length > 1 && <table><caption>Is it getting better?</caption>
      <thead><tr><th scope="col">Month due</th><th scope="col">On time</th></tr></thead>
      <tbody>{report.months.map(m => <tr key={m.name}><th scope="row">{month(m.name)}</th>
        <td><i style={{ width: `${m.on_time / m.finished * 50}%` }} aria-hidden="true" /> {m.on_time} of {m.finished}</td></tr>)}</tbody></table>}
  </>;
  return <details className="ob-check-records" id="ob-check"><summary>Got a list with dates? See who is late, who to chase and what is stuck</summary>
    <p className="ob-sub">Paste it straight from your spreadsheet, with its headings. Due dates help, but the dates things happened are enough. Leave a date blank if it hasn’t happened yet. We check it once and don’t save it. Please remove private details.</p>
    <div className="ob-samples">
      <button type="button" className="ob-btn ob-btn-sm" onClick={() => example(BILLS)}>Try unpaid bills</button>
      <button type="button" className="ob-btn ob-btn-sm" onClick={() => example(ORDERS)}>Try supplier orders</button>
      <button type="button" className="ob-btn ob-btn-sm" onClick={() => example(TRACKER)}>Try a job tracker</button>
      <button type="button" className="ob-btn ob-btn-sm" onClick={() => example(JOBS)}>Try jobs with steps</button>
      <label className="ob-btn ob-btn-sm" style={{ cursor: "pointer" }}>Upload a .csv
        <input type="file" accept=".csv,.tsv,text/csv" style={{ display: "none" }} onChange={async e => {
          const file = e.target.files?.[0]; e.target.value = ""; if (!file) return;
          if (file.size > 48_000) { change(""); setError("Choose a file under 48 KB."); return; }
          try { change(await file.text()); } catch { setError("Cannot read this file."); }
        }} /></label>
    </div>
    <label className="ob-label" htmlFor="ob-log">Your list</label>
    <textarea id="ob-log" className="ob-textarea" rows={5} maxLength={48_000} spellCheck={false} value={csv}
      placeholder={"Order no, Supplier, Promised, Arrived\n101, Sri Mills, 03/09/2026, 07/09/2026"} onChange={e => change(e.target.value)} />
    <button type="button" className="ob-btn ob-btn-primary" disabled={busy || !csv.trim()} onClick={() => check(csv)}>{busy ? "Checking…" : "Check my list"}</button>
    {error && <div role="alert" className="ob-err">{error}</div>}
    {report?.ask_dates ? <div role="alert" className="ob-unplaced"><p>{report.errors[0]}</p><div className="ob-samples">
      <button type="button" className="ob-btn ob-btn-sm" onClick={() => check(csv, "day first")}>Day first (3 April)</button>
      <button type="button" className="ob-btn ob-btn-sm" onClick={() => check(csv, "month first")}>Month first (March 4)</button></div></div>
      : !!report?.errors.length && <div role="alert" className="ob-err">{report.errors.map(e => <div key={e}>{e}</div>)}</div>}
    {report?.flow && !report.errors.length && <div className="ob-trace">
      <WhereTimeGoes report={report} flow={report.flow} added={added} onAdd={add} />
      <p className="ob-sub">Read as: {[c?.case, c?.who, c?.step].filter(Boolean).join(", ")}. Dates: {c?.done}.{!!c?.ignored.length && ` Not used: ${c.ignored.join(", ")}.`}</p>
    </div>}
    {report && !report.flow && !report.errors.length && <div className="ob-trace">
      <Chase key={asked.current} report={report} added={added} onAdd={add} />
      {!report.overdue.length ? <><div role="status" className="ob-lead">
          <h2>{report.first_step ? `Start with ${report.first_step}` : single ? onTime : "No clear starting point"}</h2>
          <p>{report.message}</p>
        </div>{habits}</>
        : report.cases > 0 && <details className="ob-then"><summary>{report.cases} already finished: {onTime}</summary><p>{report.message}</p>{habits}</details>}
      {!single && <>
        {report.first_step && report.most_often_late && report.most_often_late !== report.first_step &&
          <p><b>{report.most_often_late}</b> is late most often, but more of the final delay enters earlier.</p>}
        <table><caption>{report.cases} finished · {report.finished_late} ended late</caption>
          <thead><tr><th scope="col">Step</th><th scope="col">Late</th><th scope="col">Days added and never recovered</th></tr></thead>
          <tbody>{report.steps.map(s => <tr key={s.step}><th scope="row">{s.step}</th><td>{outOf([s.late, s.cases])}</td>
            <td><i style={{ width: `${s.days_added / most * 60}%` }} aria-hidden="true" /> {s.days_added}</td></tr>)}</tbody></table>
        {!!report.handoffs.length && <details><summary>Does lateness carry to the next step?</summary><table>
          <thead><tr><th scope="col">Handoff</th><th scope="col">Late after a late step</th><th scope="col">Late after an on-time step</th><th scope="col">Result</th></tr></thead>
          <tbody>{report.handoffs.map(h => <tr key={h.source + "→" + h.target}><th scope="row">{h.source} → {h.target}</th>
            <td>{outOf(h.late_after_late)}</td><td>{outOf(h.late_after_on_time)}</td><td>{VERDICT[h.verdict]}</td></tr>)}</tbody></table></details>}
        <p className="ob-sub">This shows where delay enters, not why. One shared cause, such as a busy week, can make two steps late together.</p>
      </>}
      {step ? <button type="button" className="ob-btn" disabled={added} onClick={() => add(step.step,
        `Review the ${step.started} late cases where delay started at ${step.step}. Record why each one slipped and agree one fix to test.`)}>
        {added ? "Added to your jobs" : `Add a ${step.step} job`}</button>
        : worst && single && !report.overdue.length && <button type="button" className="ob-btn" disabled={added} onClick={() => add(c?.who || "Late items",
          `Talk to ${worst.name}. ${worst.finished - worst.on_time} of ${worst.finished} were late, usually by ${days(worst.typical_days)}. Agree one change to try.`)}>
          {added ? "Added to your jobs" : `Add a job: talk to ${worst.name}`}</button>}
      {c && <p className="ob-sub">Read as: {[c.case, c.step, c.who, c.amount].filter(Boolean).join(", ")}. Due is “{c.due}”, done is “{c.done}”.
        {!single && report.open_rows > 0 && ` ${report.open_rows} not finished yet, so not counted.`}
        {report.not_due_yet > 0 && ` ${report.not_due_yet} not due yet.`}
        {report.undated > 0 && ` ${report.undated} marked finished without a date, so we can’t say if they were late.`}{c.ignored.length > 0 && ` Not used: ${c.ignored.join(", ")}.`}</p>}
    </div>}
  </details>;
}
