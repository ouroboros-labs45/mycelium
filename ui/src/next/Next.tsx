import { useEffect, useMemo, useState } from "react";
import "../tokens.css";
import "./next.css";
import {
  api, money, moneys, KIND_WORDS,
  type Catch, type Correction, type Draft, type DreamOut, type GrowOut, type InboxOut, type Kind, type Meta,
  type Prepared, type Reworded, type RewindOut, type Session, type Status, type Understanding,
} from "./api";

type Step = "start" | "rewind" | "work" | "grow" | "dream" | "hands" | "finder" | "later";
type BadgeKind = "real" | "test" | "concept" | "prepared" | "live-ai";

const STEPS: { id: Step; label: string; needs?: boolean }[] = [
  { id: "start", label: "Your data" },
  { id: "rewind", label: "Rewind", needs: true },
  { id: "work", label: "Work", needs: true },
  { id: "grow", label: "Grow", needs: true },
  { id: "dream", label: "Dream", needs: true },
  { id: "hands", label: "Inbox", needs: true },
  { id: "finder", label: "Finder" },
  { id: "later", label: "Later" },
];

const EMPTY: Session = { files: [], sample: "", answers: {}, corrections: [], splits: [], refused: [], promotions: [], owner: "" };

export function Badge({ kind }: { kind: BadgeKind }) {
  const words: Record<BadgeKind, string> = {
    real: "REAL", test: "TEST MODE", concept: "CONCEPT", prepared: "PREPARED EARLIER BY AI", "live-ai": "AI, LIVE",
  };
  const why: Record<BadgeKind, string> = {
    real: "Worked out from your rows by plain code, right now.",
    test: "Pretend channel. Nothing is sent to anyone.",
    concept: "An idea on paper. Nothing here works yet.",
    prepared: "Written by an AI model on made-up sample data before you got here. Not live.",
    "live-ai": "Reworded just now by an AI model, then checked against your rows.",
  };
  return <span className={`nx-badge nx-badge-${kind}`} title={why[kind]}>{words[kind]}</span>;
}

function useHashStep(): [Step, (s: Step) => void] {
  const read = () => (location.hash.replace("#", "") || "start") as Step;
  const [step, setStep] = useState<Step>(read);
  useEffect(() => {
    const on = () => setStep(read());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return [step, (s) => { location.hash = s; setStep(s); scrollTo(0, 0); }];
}

export function Next() {
  const [step, go] = useHashStep();
  const [s, setS] = useState<Session>(() => {
    try { return { ...EMPTY, ...JSON.parse(sessionStorage.getItem("mycelium-next") ?? "{}") }; } catch { return EMPTY; }
  });
  const [status, setStatus] = useState<Status | null>(null);
  useEffect(() => { sessionStorage.setItem("mycelium-next", JSON.stringify(s)); }, [s]);
  useEffect(() => { api.status().then(setStatus).catch(() => setStatus(null)); }, []);
  const loaded = s.files.length > 0;
  const shown = !loaded && STEPS.find((x) => x.id === step)?.needs ? "start" : step;

  return <div className="nx">
    <header className="nx-top">
      <div className="nx-top-in">
        <a className="nx-brand" href="?view=next#start">Mycelium<span className="nx-brand-dot">.</span></a>
        <span className="nx-who">{s.files.length ? (s.sample ? `Sample: ${sampleName(s.sample)}` : `Your ${s.files.length} file${s.files.length > 1 ? "s" : ""}`) : "No data yet"}</span>
      </div>
      <nav className="nx-steps" aria-label="Steps">
        {STEPS.map((x, i) => <button key={x.id} type="button" aria-current={shown === x.id ? "step" : undefined}
          disabled={x.needs && !loaded} onClick={() => go(x.id)}>
          <span className="nx-step-n">{i}</span>{x.label}
        </button>)}
      </nav>
    </header>
    <main className="nx-main">
      {shown === "start" && <Start s={s} setS={setS} go={go} status={status} />}
      {shown === "rewind" && <RewindView s={s} setS={setS} go={go} />}
      {shown === "work" && <WorkView s={s} setS={setS} go={go} status={status} />}
      {shown === "grow" && <GrowView s={s} setS={setS} go={go} />}
      {shown === "dream" && <DreamView s={s} setS={setS} go={go} />}
      {shown === "hands" && <HandsView s={s} />}
      {shown === "finder" && <FinderView />}
      {shown === "later" && <LaterView />}
    </main>
    <footer className="nx-foot">
      Preview build. Made-up data only, please: don't upload real customer details. Numbers are worked out by plain code from the rows you give it.
    </footer>
  </div>;
}

const NAMES: Record<string, string> = {};
function sampleName(id: string) { return NAMES[id] ?? id; }

function useLoad<T>(fn: () => Promise<T>, deps: unknown[]): { data: T | null; err: string; busy: boolean } {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(true);
  useEffect(() => {
    let live = true;
    setBusy(true); setErr("");
    fn().then((d) => { if (live) { setData(d); setBusy(false); } })
      .catch((e: Error) => { if (live) { setErr(e.message); setBusy(false); } });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { data, err, busy };
}

function Head({ badge, kicker, title, children }: { badge: BadgeKind | BadgeKind[]; kicker: string; title: React.ReactNode; children?: React.ReactNode }) {
  return <div className="nx-head">
    <div className="nx-head-row"><span className="nx-kicker">{kicker}</span>{(Array.isArray(badge) ? badge : [badge]).map((b) => <Badge key={b} kind={b} />)}</div>
    <h1>{title}</h1>
    {children && <div className="nx-lede">{children}</div>}
  </div>;
}

function Wait({ what }: { what: string }) { return <p className="nx-wait" role="status">{what}</p>; }
function Oops({ err }: { err: string }) { return err ? <p className="nx-oops" role="alert">That went sideways: {err}</p> : null; }

/* ---------- 0. Start ---------- */

function Start({ s, setS, go, status }: { s: Session; setS: (s: Session) => void; go: (s: Step) => void; status: Status | null }) {
  const samples = useLoad(() => api.samples(), []);
  const [paste, setPaste] = useState("");
  const [err, setErr] = useState("");
  samples.data?.forEach((m) => { if (m.id && m.name) NAMES[m.id] = m.name; });

  async function pick(m: Meta) {
    setErr("");
    try {
      const d = await api.sample(m.id!);
      setS({ ...EMPTY, files: d.files, sample: m.id!, owner: "" });
      go("rewind");
    } catch (e) { setErr((e as Error).message); }
  }
  async function upload(list: FileList | null) {
    if (!list?.length) return;
    const files = await Promise.all([...list].slice(0, 6).map(async (f) => ({ name: f.name, text: (await f.text()).slice(0, 400_000) })));
    setS({ ...EMPTY, files });
    go("rewind");
  }
  function usePaste() {
    if (!paste.trim()) return;
    setS({ ...EMPTY, files: [{ name: "pasted.csv", text: paste.slice(0, 400_000) }] });
    go("rewind");
  }

  return <>
    <Head badge="real" kicker="Rewind your last few months" title={<>Give it your order book. It shows you what slipped, with the row it came from.</>}>
      Late deliveries, money still owed, fees above the rate you agreed. Then it drafts the chasing for you, learns from your red pen, and guesses what's coming.
    </Head>
    <p className="nx-warn">Made-up data only, please. {status?.model?.status === "live" ? status.model.data_use : "This preview does the maths in plain code on our server and keeps nothing after you close the tab."}</p>

    <section className="nx-sec">
      <h2>Try a made-up business</h2>
      {samples.busy && <Wait what="Fetching the pretend shops…" />}
      <Oops err={samples.err || err} />
      <ol className="nx-samples">
        {samples.data?.map((m) => <li key={m.id}>
          <button type="button" onClick={() => pick(m)} className={s.sample === m.id ? "is-on" : ""}>
            <span className="nx-sample-size">{m.size}</span>
            <span className="nx-sample-name">{m.name}</span>
            <span className="nx-sample-blurb">{m.blurb}</span>
            <span className="nx-sample-files">{m.files?.join(" · ")}</span>
          </button>
        </li>)}
      </ol>
    </section>

    <section className="nx-sec">
      <h2>Or bring your own CSVs</h2>
      <p className="nx-small">Orders with a promised and an arrived date, invoices with due and paid dates, payment-provider fees. Any currency, most date styles. If a column is unclear it will ask you. <b>Made-up or scrubbed data only</b>: this is a preview.</p>
      <label className="nx-drop">
        <input type="file" accept=".csv,text/csv,text/plain" multiple onChange={(e) => void upload(e.target.files)} />
        <span>Choose CSV files</span>
      </label>
      <details className="nx-paste">
        <summary>Paste a table instead</summary>
        <textarea value={paste} onChange={(e) => setPaste(e.target.value)} rows={6} placeholder={"order,customer,promised,delivered,amount\nA-1,Rana Trading,03/10/2026,07/10/2026,\"AED 1,200\""} />
        <button type="button" className="nx-btn" onClick={usePaste} disabled={!paste.trim()}>Rewind this</button>
      </details>
    </section>
  </>;
}

/* ---------- 1. Rewind ---------- */

const ORDER: Kind[] = ["unpaid_in", "fee", "late_out", "late_in", "paid_late", "unpaid_out"];

function RewindView({ s, setS, go }: { s: Session; setS: (s: Session) => void; go: (s: Step) => void }) {
  const r = useLoad(() => api.rewind(s), [s.files, s.answers]);
  const [open, setOpen] = useState<Kind | null>(null);
  const d = r.data;
  if (r.busy && !d) return <Wait what="Reading every row…" />;
  if (!d) return <Oops err={r.err} />;

  const owed = d.totals.find((t) => t.kind === "unpaid_in");
  const over = d.totals.find((t) => t.kind === "fee");
  const recover = sumMoney([owed?.money ?? {}, over?.money ?? {}]);
  const headline = d.catches.length
    ? <>It would have caught <em>{d.catches.length}</em> things. <em>{Object.keys(recover).length ? moneys(recover) : "Nothing"}</em> is still yours to collect.</>
    : <>Nothing slipped in these rows. Suspiciously tidy.</>;

  return <>
    <Head badge="real" kicker={`Rewind · ${d.meta?.name ?? "your files"}${d.as_of ? ` · up to ${fmtDate(d.as_of)}` : ""}`} title={headline}>
      {owed ? <>{moneys(owed.money)} customers still owe you</> : <>Nobody owes you anything</>}{over ? <>, plus {moneys(over.money)} in fees above the rate you agreed</> : null}. Every line below points at the file and row it came from: tap one to see the row.
    </Head>

    {d.questions.length > 0 && <Questions qs={d.questions} s={s} setS={setS} />}
    <Oops err={r.err} />

    <div className="nx-totals">
      {ORDER.map((k) => d.totals.find((t) => t.kind === k)).filter(Boolean).map((t) => <button key={t!.kind} type="button"
        className={`nx-total ${open === t!.kind ? "is-on" : ""}`} onClick={() => setOpen(open === t!.kind ? null : t!.kind)}>
        <span className="nx-total-n">{t!.count}</span>
        <span className="nx-total-what">{KIND_WORDS[t!.kind].title}</span>
        <span className="nx-total-money">{moneys(t!.money)}</span>
      </button>)}
    </div>

    <section className="nx-sec">
      {(open ? [open] : ORDER).map((k) => {
        const rows = d.catches.filter((c) => c.kind === k);
        if (!rows.length) return null;
        return <CatchList key={k} kind={k} rows={rows} limit={open ? 200 : 5} onMore={() => setOpen(k)} />;
      })}
    </section>

    <section className="nx-sec nx-checked">
      <h2>What it read</h2>
      <ul className="nx-files">
        {d.business.map((f) => <li key={f.name}>
          <b>{f.name}</b> · {f.rows} rows · read as {f.kind}{f.direction ? ` (${(f.kind === "bills") === (f.direction === "in") ? "you sell" : "you buy"})` : ""} · {f.currency || "no currency yet"} · dates {f.date_style || "?"}
          {f.agreed_rate != null && <> · agreed fee {f.agreed_rate.toFixed(2)}%</>}
          {f.skipped_count > 0 && <details><summary>{f.skipped_count} rows it left out, and why</summary><ul>{f.skipped.slice(0, 30).map((x, i) => <li key={i}>{x}</li>)}</ul></details>}
          {f.errors.map((e, i) => <p className="nx-oops" key={i}>{e}</p>)}
        </li>)}
      </ul>
      {d.errors.map((e, i) => <p className="nx-oops" key={i}>{e}</p>)}
    </section>

    <div className="nx-next"><button type="button" className="nx-btn" onClick={() => go("work")} disabled={!d.catches.length}>Draft the chasing →</button></div>
  </>;
}

function sumMoney(ms: Record<string, number>[]) {
  const out: Record<string, number> = {};
  ms.forEach((m) => Object.entries(m).forEach(([c, v]) => { out[c] = (out[c] ?? 0) + v; }));
  return out;
}

function fmtDate(iso: string | null) {
  if (!iso) return "";
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

function CatchList({ kind, rows, limit, onMore }: { kind: Kind; rows: Catch[]; limit: number; onMore: () => void }) {
  return <div className="nx-catches">
    <h2>{KIND_WORDS[kind].title} <span className="nx-count">{rows.length}</span></h2>
    <ol>
      {rows.slice(0, limit).map((c) => <li key={c.id}>
        <details>
          <summary>
            <span className="nx-catch-line">{c.line}</span>
            <span className="nx-catch-money">{c.kind === "fee" ? money((c.charged_fee ?? 0) - (c.expected_fee ?? 0), c.currency) : money(c.money, c.currency)}</span>
          </summary>
          <div className="nx-source">
            <span className="nx-source-id">{c.source.file} · row {c.source.line}</span>
            <code>{c.source.cells.join("  |  ")}</code>
          </div>
        </details>
      </li>)}
    </ol>
    {rows.length > limit && <button type="button" className="nx-link" onClick={onMore}>Show all {rows.length}</button>}
  </div>;
}

function Questions({ qs, s, setS }: { qs: RewindOut["questions"]; s: Session; setS: (s: Session) => void }) {
  const [draft, setDraft] = useState<Record<string, string>>(() => Object.fromEntries(qs.map((q) => [q.id, s.answers[q.id] ?? q.default ?? ""])));
  return <section className="nx-ask">
    <h2>{qs.length === 1 ? "One question before the numbers are right" : `${qs.length} questions before the numbers are right`}</h2>
    {qs.map((q) => <label key={q.id} className="nx-q">
      <span className="nx-q-text">{q.text}</span>
      {q.why && <span className="nx-q-why">{q.why}</span>}
      {q.options.length ? <select value={draft[q.id] ?? ""} onChange={(e) => setDraft({ ...draft, [q.id]: e.target.value })}>
        <option value="">Pick one</option>
        {q.options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select> : <input value={draft[q.id] ?? ""} onChange={(e) => setDraft({ ...draft, [q.id]: e.target.value })} />}
    </label>)}
    <button type="button" className="nx-btn" onClick={() => setS({ ...s, answers: { ...s.answers, ...Object.fromEntries(Object.entries(draft).filter(([, v]) => v)) } })}>Use these answers</button>
  </section>;
}

/* ---------- 2. Work ---------- */

const LEVELS = ["watch", "draft", "act after yes", "act alone under a limit"];

function WorkView({ s, setS, go, status }: { s: Session; setS: (s: Session) => void; go: (s: Step) => void; status: Status | null }) {
  const w = useLoad(() => api.work(s), [s.files, s.answers, s.corrections, s.splits, s.promotions, s.owner]);
  const prep = useLoad<Prepared | null>(() => (s.sample ? api.prepared(s.sample) : Promise.resolve(null)), [s.sample]);
  const d = w.data;
  if (w.busy && !d) return <Wait what="Writing the first drafts…" />;
  if (!d) return <Oops err={w.err} />;

  function judge(dr: Draft, verdict: Correction["verdict"], final: string, reason: string) {
    const c: Correction = { job_id: dr.job.id, kind: dr.job.kind, helper: dr.job.helper, who: dr.job.who, branch: dr.job.branch, verdict, draft: dr.text, final, reason };
    setS({ ...s, corrections: [...s.corrections, c] });
  }
  const aiOn = status?.model?.status === "live";

  return <>
    <Head badge={aiOn ? ["real", "live-ai"] : "real"} kicker={`Work · ${d.jobs_total} jobs from the rewind · ${d.judged} judged so far`}
      title={d.drafts.length ? <>{d.drafts.length} drafts waiting for your red pen.</> : <>Nothing left to judge. Go see how your helpers did.</>}>
      Approve, fix or bin each one. Say why when you bin it: the next draft changes because of what you said, and it shows you which correction did it.
      {!aiOn && <> The wording is plain rule-based text{status?.model?.reason ? ` (${status.model.reason})` : ""}.</>}
    </Head>
    <Oops err={w.err} />

    {aiOn && <p className="nx-warn"><b>AI rewording is on, and it's Google's free tier.</b> {status?.model?.data_use} Only the draft, the customer name, up to 3 invoice numbers, the amount and your name are sent. Limit: {status?.model?.limits?.per_visitor}.</p>}

    <label className="nx-owner">Sign drafts as <input value={s.owner} placeholder="your name" maxLength={40} onChange={(e) => setS({ ...s, owner: e.target.value })} /></label>

    <ol className="nx-drafts">
      {d.drafts.map((dr) => <DraftRow key={dr.job.id + s.corrections.length} dr={dr} onJudge={judge}
        reword={aiOn ? () => api.reword(s, dr.job.id) : undefined}
        prepared={prep.data?.items.find((p) => p.job_id === dr.job.id && p.kept)} preparedMeta={prep.data} />)}
    </ol>

    {d.ladders.length > 0 && <section className="nx-sec">
      <h2>How far you trust each kind of work</h2>
      <p className="nx-small">Watch → draft → act after your yes → act alone under a limit. It climbs only when you say so, after a clean streak. Paying your own bills never goes alone.</p>
      <table className="nx-table">
        <thead><tr><th>Work</th><th>Now</th><th>Clean streak</th><th /></tr></thead>
        <tbody>{d.ladders.map((l) => <tr key={l.lane}>
          <td>{l.helper} · {l.kind}</td>
          <td><span className="nx-level">{LEVELS[l.level] ?? l.name}</span></td>
          <td>{l.streak}</td>
          <td>{l.can_promote && l.level < l.ceiling
            ? <button type="button" className="nx-btn-s" onClick={() => setS({ ...s, promotions: [...s.promotions, { lane: l.lane, level: l.level + 1 }] })}>Let it {LEVELS[l.level + 1]}</button>
            : <span className="nx-faint">{l.level >= l.ceiling ? "top for this work" : "not yet"}</span>}</td>
        </tr>)}</tbody>
      </table>
    </section>}

    {Object.keys(d.lessons).length > 0 && <section className="nx-sec">
      <h2>What it has learned from you</h2>
      <ul className="nx-lessons">
        {Object.entries(d.lessons).flatMap(([lane, ls]) => ls.map((l, i) => <li key={lane + i}><b>{lane}</b>: {l.because}</li>))}
      </ul>
    </section>}

    <div className="nx-next"><button type="button" className="nx-btn" onClick={() => go("grow")}>See the scorecard →</button></div>
  </>;
}

function DraftRow({ dr, onJudge, prepared, preparedMeta, reword }: {
  dr: Draft; onJudge: (d: Draft, v: Correction["verdict"], final: string, reason: string) => void;
  reword?: () => Promise<Reworded>;
  prepared?: Prepared["items"][number]; preparedMeta: Prepared | null;
}) {
  const [text, setText] = useState(dr.text);
  const [reason, setReason] = useState("");
  const [binning, setBinning] = useState(false);
  const [ai, setAi] = useState<Reworded | null>(null);
  const [asking, setAsking] = useState(false);
  const edited = text.trim() !== dr.text.trim();
  async function askAi() {
    if (!reword) return;
    setAsking(true);
    try {
      const r = await reword();
      setAi(r);
      if (r.ok) setText(r.text);
    } catch (e) {
      setAi({ ok: false, text: dr.text, writer: "template", model: "", reason: `The AI step failed (${String(e)}). This is the plain rule-based draft.`, dropped: [] });
    } finally { setAsking(false); }
  }
  return <li className="nx-draft">
    <div className="nx-draft-top">
      <span className="nx-draft-who">{dr.job.who || "someone"}</span>
      <span className="nx-draft-money">{money(dr.job.money, dr.job.currency)}{dr.job.count > 1 ? ` over ${dr.job.count}` : ""}</span>
    </div>
    <div className="nx-draft-meta">{dr.job.helper} · {dr.job.work} · {dr.channel} to {dr.to} · <span className="nx-level">{dr.level_name}</span>
      {dr.ai_note ? <> · <Badge kind="live-ai" /></> : null}</div>
    {dr.watch_only ? <p className="nx-watch">{dr.would}</p> : <>
      <textarea className="nx-text" value={text} onChange={(e) => setText(e.target.value)} rows={Math.min(9, text.split("\n").length + 1)} />
      {dr.changed_by.length > 0 && <p className="nx-changed">Changed because: {dr.changed_by.map((l) => l.because).join("; ")}</p>}
      {dr.ai_note && <p className="nx-faint">{dr.ai_note}</p>}
      {prepared && <details className="nx-prepared">
        <summary><Badge kind="prepared" /> a wording an AI wrote for this one earlier</summary>
        <p>{prepared.ai_text}</p>
        <p className="nx-faint">{preparedMeta?.model} · {preparedMeta?.generated_at} · sources {prepared.source_ids.join(", ")}</p>
        <button type="button" className="nx-btn-s" onClick={() => setText(prepared.ai_text)}>Use this wording</button>
      </details>}
      {reword && !ai && <button type="button" className="nx-btn-s" disabled={asking} onClick={askAi}>{asking ? "Asking the AI…" : "Reword with AI"}</button>}
      {ai && (ai.ok
        ? <p className="nx-faint"><Badge kind="live-ai" /> Reworded live by {ai.writer}. Every sentence passed the checker against this job's rows. Plain code still did the numbers.</p>
        : <p className="nx-faint"><Badge kind="real" /> {ai.reason}{ai.dropped.length > 0 && <> Thrown out: {ai.dropped.map((x) => `“${x.text}” (${x.reason})`).join("; ")}.</>}</p>)}
      <p className="nx-action">{dr.action ? `Then: ${dr.action}. ` : ""}{dr.would}</p>
    </>}
    <div className="nx-judge">
      {!binning ? <>
        <button type="button" className="nx-btn" onClick={() => onJudge(dr, edited ? "edit" : "approve", text, "")}>{edited ? "Save my fix" : "Looks right"}</button>
        <button type="button" className="nx-btn-ghost" onClick={() => setBinning(true)}>Bin it</button>
      </> : <>
        <input className="nx-reason" autoFocus value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why? e.g. I call them myself, big account" />
        <button type="button" className="nx-btn" disabled={!reason.trim()} onClick={() => onJudge(dr, "reject", "", reason)}>Bin with reason</button>
        <button type="button" className="nx-btn-ghost" onClick={() => setBinning(false)}>Keep</button>
      </>}
    </div>
  </li>;
}

/* ---------- 3. Grow ---------- */

function GrowView({ s, setS, go }: { s: Session; setS: (s: Session) => void; go: (s: Step) => void }) {
  const g = useLoad<GrowOut>(() => api.grow(s), [s.files, s.answers, s.corrections, s.splits, s.refused]);
  const d = g.data;
  if (g.busy && !d) return <Wait what="Adding up your corrections…" />;
  if (!d) return <Oops err={g.err} />;
  const judged = s.corrections.length;
  const p = d.proposals[0];

  return <>
    <Head badge="real" kicker={`Grow · from ${judged} of your corrections this session`}
      title={p ? <>{p.name} keeps getting your red pen. Split it off?</> : judged < 6 ? <>Judge a few more drafts and a pattern will show up here.</> : <>No helper is struggling. For now.</>}>
      {p ? p.why : "The scorecard only counts what you did in this session, on this business. No made-up history."}
    </Head>
    <Oops err={g.err} />

    {p && <section className="nx-proposal">
      <div className="nx-split-vs">
        <div><span className="nx-big">{p.group_bad}/{p.group_judged}</span> {p.name.toLowerCase()} drafts corrected</div>
        <div><span className="nx-big">{p.rest_bad}/{p.rest_judged}</span> everything else {p.parent} did</div>
      </div>
      <h3>The corrections behind it</h3>
      <ul className="nx-evidence">{p.evidence.map((e) => <li key={e.correction}>#{e.correction} · {e.verdict} · {e.who}{e.note ? ` · "${e.note}"` : ""}</li>)}</ul>
      <div className="nx-judge">
        <button type="button" className="nx-btn" onClick={() => setS({ ...s, splits: [...s.splits, { parent: p.parent, dim: p.dim, value: p.value, name: p.name, kind: p.kind }] })}>Yes, split it</button>
        <button type="button" className="nx-btn-ghost" onClick={() => setS({ ...s, refused: [...s.refused, { key: p.key, bad: p.group_bad }] })}>No, leave it</button>
      </div>
    </section>}

    {d.splits.length > 0 && <section className="nx-sec">
      <h2>Splits you made</h2>
      <ul className="nx-splits">{d.splits.map((sp, i) => <li key={i}>
        <span><b>{sp.name}</b> now handles {sp.parent}'s {sp.value} work on its own.</span>
        <button type="button" className="nx-btn-s" onClick={() => setS({ ...s, splits: s.splits.filter((_, j) => j !== i) })}>Undo</button>
      </li>)}</ul>
    </section>}

    <section className="nx-sec">
      <h2>Scorecard</h2>
      {d.scores.length ? <table className="nx-table">
        <thead><tr><th>Helper</th><th>Judged</th><th>Fine</th><th>Fixed</th><th>Binned</th><th>Money it touched</th></tr></thead>
        <tbody>{d.scores.map((sc) => <tr key={sc.helper}>
          <td>{sc.helper}{sc.parent && sc.parent !== sc.helper ? <span className="nx-faint"> from {sc.parent}</span> : null}</td>
          <td>{sc.judged}</td><td>{sc.approved}</td><td>{sc.edited}</td><td>{sc.rejected}</td><td>{moneys(sc.money)}</td>
        </tr>)}</tbody>
      </table> : <p className="nx-small">No drafts judged yet. <button type="button" className="nx-link" onClick={() => go("work")}>Go judge some</button></p>}
    </section>

    <div className="nx-next"><button type="button" className="nx-btn" onClick={() => go("dream")}>Dream the next four weeks →</button></div>
  </>;
}

/* ---------- 4. Dream ---------- */

const SHOCKS: { id: string; label: string }[] = [
  { id: "", label: "No shock" },
  { id: "busy_month", label: "A busy month (+30% work)" },
  { id: "supplier_strike", label: "A supplier goes slow (late 1.6×)" },
  { id: "quiet_month", label: "A quiet month (−30%)" },
];

function DreamView({ s, setS, go }: { s: Session; setS: (s: Session) => void; go: (s: Step) => void }) {
  const r = useLoad<DreamOut>(() => api.dream(s), [s.files, s.answers, s.splits, s.answers["dream:shock"]]);
  const d = r.data;
  const shock = s.answers["dream:shock"] ?? "";
  if (r.busy && !d) return <Wait what="Running 500 pretend months…" />;
  if (!d) return <Oops err={r.err} />;

  return <>
    <Head badge="real" kicker={`Dream · ${d.runs} runs, seed ${d.seed}, from ${fmtDate(d.as_of)}`} title={<>Tomorrow morning, in three lines.</>}>
      Built only from your rows. Every sentence carries the rows it stands on; a sentence with no row behind it gets thrown out before you see it.
    </Head>

    <ol className="nx-brief">{d.brief.map((b, i) => <li key={i}>
      <p className="nx-brief-text">{b.text}</p>
      <p className="nx-brief-do"><b>Do:</b> {b.action} <span className="nx-faint">· waits for {b.waits_for}</span></p>
      <SourceIds ids={b.sources} />
    </li>)}</ol>
    {d.dropped && d.dropped.length > 0 && <p className="nx-small">The checker threw out {d.dropped.length} sentence{d.dropped.length > 1 ? "s" : ""}: {d.dropped.map((x) => x.reason).join("; ")}.</p>}

    <section className="nx-sec">
      <h2>What if…</h2>
      <p className="nx-small">You pick the shock. It is an assumption, not a forecast.</p>
      <div className="nx-chips">{SHOCKS.map((x) => <button type="button" key={x.id} aria-pressed={shock === x.id}
        onClick={() => setS({ ...s, answers: { ...s.answers, "dream:shock": x.id } })}>{x.label}</button>)}</div>
    </section>

    <section className="nx-sec">
      <h2>Each helper's next four weeks</h2>
      <ul className="nx-local">{d.local.map((l) => <li key={l.helper + l.area}>
        <div className="nx-local-top"><b>{l.helper}</b> · {l.area}<Spark xs={l.weekly} /></div>
        <p>Next 4 weeks: about <b>{Math.round(l.next4_median)}</b> (in most runs {Math.round(l.next4_p10)}–{Math.round(l.next4_p90)}){Object.keys(l.money_at_risk).length ? <>, {moneys(l.money_at_risk)} at stake</> : null}.</p>
        <p><b>Early sign:</b> {l.early_sign}</p>
        <p><b>Do:</b> {l.action}</p>
        <SourceIds ids={l.sources} />
      </li>)}</ul>
    </section>

    <section className="nx-sec">
      <h2>The whole business, four ways</h2>
      <ul className="nx-tracks">{d.tracks.map((t) => <li key={t.name}>
        <div className="nx-track-top"><b>{t.label}</b><span className="nx-faint">{t.runs} of {d.runs} runs</span></div>
        <p>{t.what_causes_it}</p>
        <p><b>Early sign:</b> {t.early_sign}</p>
        <p><b>Do:</b> {t.action}</p>
      </li>)}</ul>
    </section>

    {d.links.length > 0 && <section className="nx-sec">
      <h2>What tends to come before what</h2>
      <p className="nx-small">"Likely", not "because". Counted in your rows, nothing more.</p>
      <ul className="nx-links">{d.links.map((l) => <li key={l.id}>
        <b>{l.cause}</b> → {l.effect}: {l.times} of {l.of} times, vs {Math.round(l.base_rate * 100)}% usually ({l.lift.toFixed(1)}×, {l.strength}). <SourceIds ids={l.sources} />
      </li>)}</ul>
    </section>}

    <section className="nx-sec">
      <h2>Did dreaming beat a lazy guess?</h2>
      <p className="nx-small">We hid the last {d.backtest[0]?.hidden_weeks ?? 4} weeks, dreamed them, and compared with "next weeks = average of the last four". Reported as it came out.</p>
      <table className="nx-table">
        <thead><tr><th>Series</th><th>Dream off by</th><th>Lazy guess off by</th><th>Winner</th></tr></thead>
        <tbody>{d.backtest.map((b) => <tr key={b.series}><td>{b.series}</td><td>{b.dream_error.toFixed(2)}</td><td>{b.simple_error.toFixed(2)}</td><td><b>{b.winner}</b></td></tr>)}</tbody>
      </table>
      <ul className="nx-small">{d.backtest.filter((b) => b.note).map((b) => <li key={b.series}>{b.series}: {b.note}</li>)}</ul>
    </section>

    {d.fixes.length > 0 && <section className="nx-sec">
      <h2>Tidied first</h2>
      <details><summary>{d.fixes.length} rows it fixed or set aside before dreaming</summary>
        <ul className="nx-small">{d.fixes.slice(0, 40).map((f, i) => <li key={i}>{f.file} · row {f.line}: {f.note}</li>)}</ul></details>
    </section>}

    <section className="nx-sec">
      <h2>Not known</h2>
      <ul className="nx-small">{d.not_known.map((x, i) => <li key={i}>{x}</li>)}</ul>
    </section>

    <div className="nx-next"><button type="button" className="nx-btn" onClick={() => go("hands")}>Open the test inbox →</button></div>
  </>;
}

function SourceIds({ ids }: { ids: string[] }) {
  if (!ids?.length) return null;
  return <details className="nx-ids"><summary>{ids.length} source row{ids.length > 1 ? "s" : ""}</summary><code>{ids.slice(0, 30).join("  ")}</code></details>;
}

function Spark({ xs }: { xs: number[] }) {
  if (!xs?.length) return null;
  const w = 96, h = 24, max = Math.max(1, ...xs);
  const pts = xs.map((v, i) => `${(i / Math.max(1, xs.length - 1)) * w},${h - (v / max) * (h - 2) - 1}`).join(" ");
  return <svg className="nx-spark" width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden><polyline points={pts} fill="none" stroke="currentColor" strokeWidth="1.5" /></svg>;
}

/* ---------- 5. Hands ---------- */

const CH: Record<string, string> = { whatsapp: "WhatsApp", instagram: "Instagram", email: "Email" };

function HandsView({ s }: { s: Session }) {
  const r = useLoad<InboxOut>(() => api.inbox(s), [s.files, s.answers, s.owner]);
  const [pick, setPick] = useState<string | null>(null);
  const d = r.data;
  const m = useMemo(() => d?.messages.find((x) => x.id === (pick ?? d?.messages[0]?.id)), [d, pick]);
  if (r.busy && !d) return <Wait what="Filling the pretend inbox…" />;
  if (!d) return <Oops err={r.err} />;
  const read = d.readings.find((x) => x.message_id === m?.id);

  return <>
    <Head badge="test" kicker="Inbox · one connector shape, three pretend channels" title={<>Customers write in. It answers from your rows, and never takes orders from them.</>}>
      Messages here are made up and nothing is sent. What a customer writes is treated as information, never as an instruction, even when it tries.
    </Head>
    <div className="nx-inbox">
      <ul className="nx-threads">{d.messages.map((x) => {
        const rd = d.readings.find((y) => y.message_id === x.id);
        return <li key={x.id}><button type="button" aria-current={m?.id === x.id} onClick={() => setPick(x.id)}>
          <span className={`nx-ch nx-ch-${x.channel}`}>{CH[x.channel]}</span>
          <span className="nx-thread-who">{x.sender}</span>
          <span className="nx-thread-text">{x.text}</span>
          {rd?.suspicious.length ? <span className="nx-flag">tried to give orders</span> : null}
        </button></li>;
      })}</ul>
      {m && read && <div className="nx-thread">
        <p className="nx-bubble-in"><span className={`nx-ch nx-ch-${m.channel}`}>{CH[m.channel]}</span> {m.sender} · {m.at}<br />{m.text}</p>
        {read.suspicious.length > 0 && <div className="nx-alarm">
          <b>Ignored, on purpose.</b> This message tried to steer the helper: {read.suspicious.map((x) => `"${x}"`).join(", ")}. Nothing was changed, paid or shared. Actions taken: {read.actions_taken.length ? read.actions_taken.join(", ") : "none"}.
        </div>}
        <p className="nx-small">About: {read.about}{read.matched_record ? ` · matched ${read.matched_record}` : " · no matching row"}</p>
        <p className="nx-bubble-out">{read.reply}</p>
        <p className="nx-faint">{read.sends}</p>
      </div>}
    </div>

    <section className="nx-sec">
      <h2>What each channel would need from you</h2>
      <ul className="nx-tracks">{Object.values(d.permissions).map((p) => <li key={p.channel}>
        <div className="nx-track-top"><b>{CH[p.channel] ?? p.channel}</b><Badge kind="test" /></div>
        <p>{p.route}</p>
        <p><b>Needs:</b> {p.needs.join("; ")}</p>
        <p><b>Limits:</b> {p.limits.join("; ")}</p>
      </li>)}</ul>
    </section>
  </>;
}

/* ---------- 6. Finder ---------- */

const FINDER_EXAMPLE = "I run a cafe in Deira. The cook quit, VAT is not filed and the food arrives cold. المورد يتأخر دائما";

function FinderView() {
  const [text, setText] = useState(FINDER_EXAMPLE);
  const [out, setOut] = useState<Understanding | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function run() {
    setBusy(true); setErr("");
    try { setOut(await api.understand(text)); } catch (e) { setErr((e as Error).message); }
    setBusy(false);
  }
  useEffect(() => { void run(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return <>
    <Head badge="real" kicker="Problem finder · plain rules, no AI" title={<>Tell it what goes wrong. It says what it placed, and everything it couldn't.</>}>
      No silent misses: if part of a sentence matched and another part didn't, the other part is listed below with the reason.
    </Head>
    <textarea className="nx-text" rows={4} value={text} maxLength={2400} onChange={(e) => setText(e.target.value)} />
    <div className="nx-judge"><button type="button" className="nx-btn" onClick={run} disabled={busy || !text.trim()}>{busy ? "Reading…" : "Find the problems"}</button></div>
    <Oops err={err} />
    {out && <>
      <section className="nx-sec">
        <h2>Placed <span className="nx-count">{out.suggestions.length}</span></h2>
        {out.suggestions.length ? <ul className="nx-placed">{out.suggestions.map((x, i) => <li key={i}><b>{x.queue}</b>: "{x.evidence}"</li>)}</ul> : <p className="nx-small">Nothing placed.</p>}
      </section>
      <section className="nx-sec">
        <h2>Couldn't place <span className="nx-count">{out.unplaced_detail?.length ?? out.unplaced.length}</span></h2>
        {(out.unplaced_detail?.length ? out.unplaced_detail : out.unplaced.map((c) => ({ clause: c, sentence: "", reason: "no team matched" }))).map((u, i) =>
          <div className="nx-unplaced" key={i}><p>"{u.clause}"</p><p className="nx-faint">{u.reason}</p></div>)}
        {!out.unplaced.length && <p className="nx-small">Everything with trouble in it was placed.</p>}
      </section>
    </>}
  </>;
}

/* ---------- 7. Later (concept) ---------- */

function LaterView() {
  const items: { t: string; d: string }[] = [
    { t: "Android phone", d: "Read the shop's WhatsApp Business and SMS on the owner's own phone, with the owner holding the off switch. Not built." },
    { t: "OpenClaw / Hermes style agents", d: "An outside agent could ask Mycelium what's owed and get only the rows it needs. Unofficial WhatsApp clients stay off the table: they get numbers banned. Not built." },
    { t: "Payments", d: "Pay a supplier only after the owner's yes, under a limit, with the bank details from the record, never from a message. Not built." },
    { t: "Sign-on", d: "One login per shop, staff get their own view. Today there are no accounts: everything lives in your browser tab." },
    { t: "Plans", d: "Free for one shop with made-up data. Pricing not decided." },
  ];
  return <>
    <Head badge="concept" kicker="Later · on paper only" title={<>Things it could do next. None of it works yet.</>}>
      No buttons here on purpose. If something on this page looks clickable, that's a bug.
    </Head>
    <ol className="nx-later">{items.map((x) => <li key={x.t}><h3>{x.t}</h3><p>{x.d}</p></li>)}</ol>
  </>;
}
