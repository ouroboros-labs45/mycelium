import type { CaseReport, Flow } from "../customStore";

const days = (n: number) => { const d = Math.round(n); return `${d} ${d === 1 ? "day" : "days"}`; };
const team = (from: string, to: string) => /paid|payment/i.test(to) ? "Getting paid" : /deliver|dispatch|ship/i.test(to) ? "Delivery" : `${from} to ${to}`.slice(0, 60);

/** The usual order of the work, how long each part takes, and what is waiting too long today. */
export function WhereTimeGoes({ report: r, flow: f, added, onAdd }: { report: CaseReport; flow: Flow; added: boolean; onAdd: (team: string, request: string) => void }) {
  const slow = f.slowest === null ? null : f.gaps[f.slowest];
  const most = Math.max(1, ...f.gaps.map(g => g.average)), [first] = f.stuck;
  const title = slow ? `Most time goes between ${slow.source} and ${slow.target}`
    : f.gaps.length === 1 && f.average_total !== null ? `${days(f.average_total)} from ${f.stages[0]} to ${f.stages[1]}` : "No clear slow stage yet";
  const job = first ? { label: `Add a job: check ${f.stuck_count === 1 ? first.case : `${f.stuck_count} stuck jobs`}`, team: team(first.since, first.waiting_for),
      text: `Find out why ${f.stuck.slice(0, 5).map(s => s.case).join(", ")}${f.stuck_count > 5 ? ` and ${f.stuck_count - 5} more` : ""} ${f.stuck_count === 1 ? "is" : "are"} still waiting. Start with ${first.case}: ${days(first.days)} waiting for “${first.waiting_for}”.` }
    : slow && { label: `Add a job: speed up ${slow.target}`, team: team(slow.source, slow.target),
      text: `Look at the jobs that waited longest between ${slow.source} and ${slow.target} (up to ${days(slow.longest)}). Agree one change to test.` };
  return <section className="ob-chase" aria-label="Where the time goes">
    <div role="status" className="ob-lead"><h2>{title}</h2><p>{r.message}</p></div>
    {!!f.gaps.length && f.gaps.length > 1 && <table className="ob-flow"><caption>How the work flows, from {f.finished} finished</caption>
      <thead><tr><th scope="col">From, to</th><th scope="col">Average</th><th scope="col">Longest</th></tr></thead>
      <tbody>{f.gaps.map(g => <tr key={g.source + g.target}><th scope="row">{g.source} → {g.target}</th>
        <td><i style={{ width: `${g.average / most * 90}%` }} aria-hidden="true" />{days(g.average)}</td><td>{days(g.longest)}</td></tr>)}</tbody></table>}
    {first && <table><caption>{f.stuck_count} waiting too long today{f.stuck_count > f.stuck.length && `, worst ${f.stuck.length} shown`}</caption>
      <thead><tr><th scope="col">{r.columns?.case !== "each row" ? r.columns?.case : r.columns.who || "Row"}</th><th scope="col">Waiting for</th><th scope="col">So far</th></tr></thead>
      <tbody>{f.stuck.map(s => <tr key={s.case}><th scope="row">{s.case}{s.who && ` (${s.who})`}</th><td>{s.waiting_for}</td>
        <td>{days(s.days)}. Most take {s.limit === 0 ? "less than a day" : `${days(s.limit)} or less`}.</td></tr>)}</tbody></table>}
    {job && <button type="button" className="ob-btn ob-btn-primary" disabled={added} onClick={() => onAdd(job.team, job.text)}>{added ? "Added to your jobs" : job.label}</button>}
    <p className="ob-sub">This shows where days pass, not whose fault it is.
      {f.out_of_order > 0 && ` ${f.out_of_order} left out because a later stage has an earlier date.`}</p>
  </section>;
}
