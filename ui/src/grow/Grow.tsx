// "Run a different business": the judge owns an example Umrah travel company (synthetic, simulated time),
// answers real hotel offers from the live sandbox (/api/sandbox), ends the week, and the engine's real
// weekly check decides whether the hotel helper splits into a Madinah and a Makkah specialist.
// The split picture plays only after the engine has confirmed the split.
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import "../front/front.css";
import "./grow.css";
import { Thread, type Pace } from "./Thread";

type Check = { name: string; label: string; value: number; limit: number; passed: boolean };
type Rule = {
  state: string; city_counted: string; rejections_counted: number; rejections_needed: number;
  count_line: string; rejections_by_city: Record<string, number>; main: Check;
};
type Offer = {
  offer_id: string; when: string; city: string; distance: string; currency: string;
  hotel_asked_per_night: number; our_offer_per_night: number; share_of_ask_pct: number; from_helper: string;
};
type Helper = { id: string; name: string; status: string };
type View = { session: { id: string; simulated_now: string }; team: Helper[]; rule: Rule; offers_left: number };
type EndWeek = View & { changed: boolean; headline: string; why: string; before_after?: { before: Offer; after: Offer; note: string } };
type Advance = View & { to_week: number; weeks_run: { week: number; bookings?: number; evolution: string[] }[]; sales: { status: string } };
type Fail = { kind: "busy" | "expired" | "error"; text: string };
type Phase =
  | { k: "starting" } | { k: "offer" } | { k: "ending" }
  | { k: "split"; w: EndWeek } | { k: "same"; w: EndWeek }
  | { k: "weeks" } | { k: "woke"; headline: string; why: string } | { k: "fail"; f: Fail };

const BASE = "api/sandbox";   // relative: works behind a /port/N/ prefix
class SbError extends Error { constructor(public status: number, public body: any) { super(body?.detail || `HTTP ${status}`); } }
async function sb<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, { method, headers: body ? { "content-type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new SbError(r.status, j);
  return j as T;
}

const DAYS: Record<string, string> = { Mon: "Monday", Tue: "Tuesday", Wed: "Wednesday", Thu: "Thursday", Fri: "Friday", Sat: "Saturday", Sun: "Sunday" };
const dayOf = (s: string) => DAYS[s.slice(0, 3)] ?? "";
const sar = (n: number) => `SAR ${Math.round(n)}`;
const q = new URLSearchParams(location.search);
const FREEZE = q.has("freeze") ? Number(q.get("freeze")) : null;   // QA only: hold the split picture at this point (0..1)
const reduced = () => FREEZE !== null || matchMedia("(prefers-reduced-motion: reduce)").matches;

function Slip({ o, tag, children, low }: { o: Offer; tag: string; children?: ReactNode; low?: boolean }) {
  return (
    <div className="sh gs-sh">
      <article className="pp gs" aria-label={`Offer for a hotel in ${o.city}`}>
        <p className="gs-tag">{tag}</p>
        <p className="gs-where"><b>{o.city}</b>, {o.distance}</p>
        <div className="gs-nums">
          <div><span>The hotel asked</span><b>{sar(o.hotel_asked_per_night)}</b><small>a night</small></div>
          <div className={low ? "low" : "fair"}><span>We would offer</span><b>{sar(o.our_offer_per_night)}</b><small>{o.share_of_ask_pct}% of what they asked</small></div>
        </div>
        {children}
      </article>
    </div>
  );
}

const STEPS = ["Answer offers", "End the week", "See what changed", "Later weeks"];
function Progress({ at }: { at: number }) {
  return (
    <ol className="gp" aria-label="Where you are">
      {STEPS.map((s, i) => <li key={s} className={i < at ? "done" : i === at ? "now" : ""} aria-current={i === at ? "step" : undefined}>{s}</li>)}
    </ol>
  );
}

export function Grow() {
  const [phase, setPhase] = useState<Phase>({ k: "starting" });
  const [view, setViewRaw] = useState<View | null>(null);
  const [offer, setOffer] = useState<Offer | null>(null);
  const [tally, setTally] = useState({ approved: 0, rejected: 0 });
  const atEnd = useRef(0);
  const base = useRef<number | null>(null);   // Madinah rejections on record before the judge started
  const [moved, setMoved] = useState("");
  const [busy, setBusy] = useState(false);
  const [week, setWeek] = useState(3);
  const [bookings, setBookings] = useState<number | null>(null);
  const [split, setSplit] = useState(0);
  const [swell, setSwell] = useState(0);
  const [isSplit, setIsSplit] = useState(false);
  const [postSplitAnswered, setPostSplitAnswered] = useState(false);
  const sid = useRef("");
  const head = useRef<HTMLHeadingElement>(null);
  // responses differ in shape (answer has no session block): merge, never replace
  const setView = useCallback((r: any) => setViewRaw((v) => ({ ...(v ?? {}), ...r,
    session: { ...(v?.session ?? {}), ...(r.session ?? {}), simulated_now: r.simulated_now ?? r.session?.simulated_now ?? v?.session?.simulated_now ?? "" },
    team: r.team ?? v?.team ?? [], rule: r.rule ?? v?.rule } as View)), []);

  const fail = useCallback((e: unknown) => {
    if (e instanceof SbError && e.status === 410) setPhase({ k: "fail", f: { kind: "expired", text: "This copy is no longer available. It timed out or the demo moved to another server. Your answers were not kept." } });
    else setPhase({ k: "fail", f: { kind: "error", text: e instanceof SbError ? e.message : "The sandbox could not be reached. Check your connection and try again." } });
  }, []);

  const nextOffer = useCallback(async () => {
    const r = await sb<{ offer: Offer | null; status: string }>(`/${sid.current}/offer`);
    setOffer(r.status === "no_more_offers" ? null : r.offer);
  }, []);

  const start = useCallback(async () => {
    if (sid.current) { void fetch(`${BASE}/${sid.current}`, { method: "DELETE" }).catch(() => {}); sid.current = ""; }
    setPhase({ k: "starting" }); setTally({ approved: 0, rejected: 0 }); base.current = null; setMoved(""); setWeek(3); setBookings(null);
    setSplit(0); setSwell(0); setIsSplit(false); setPostSplitAnswered(false); setOffer(null);
    try {
      const r = await sb<any>("/umrah/start", "POST");
      if (r.status === "busy" || r.status === "unavailable") { setPhase({ k: "fail", f: { kind: "busy", text: r.detail } }); return; }
      sid.current = r.session.id; setView(r);
      await nextOffer();
      setPhase({ k: "offer" });
    } catch (e) { fail(e); }
  }, [fail, nextOffer, setView]);

  useEffect(() => { document.title = "Noor Umrah Tours · mycelium"; void start(); }, [start]);
  useEffect(() => {   // give the place back when the visitor leaves
    const bye = () => { if (sid.current) void fetch(`${BASE}/${sid.current}`, { method: "DELETE", keepalive: true }).catch(() => {}); };
    addEventListener("pagehide", bye); return () => removeEventListener("pagehide", bye);
  }, []);
  useEffect(() => { if (phase.k !== "starting") head.current?.focus({ preventScroll: true }); }, [phase.k]);

  const answer = async (decision: "approve" | "reject") => {
    if (!offer || busy) return;
    setBusy(true);
    try {
      const r = await sb<View>(`/${sid.current}/answer`, "POST", { offer_id: offer.offer_id, decision });
      setView(r);
      setTally((t) => decision === "approve" ? { ...t, approved: t.approved + 1 } : { ...t, rejected: t.rejected + 1 });
      setMoved(decision === "approve" ? "You sent it. The offer goes to the hotel." : "You rejected it. The helper will not send it.");
      if (isSplit) setPostSplitAnswered(true);
      await nextOffer();
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const animate = (from: number, to: number, ms: number, set: (n: number) => void) => new Promise<void>((done) => {
    if (reduced()) { set(to); done(); return; }
    const t0 = performance.now();
    const tick = (t: number) => { const k = Math.min(1, (t - t0) / ms); set(from + (to - from) * k); if (k < 1) requestAnimationFrame(tick); else done(); };
    requestAnimationFrame(tick);
  });

  const endWeek = async () => {
    setBusy(true); setPhase({ k: "ending" });
    try {
      atEnd.current = view?.rule?.rejections_by_city?.Madinah ?? 0;
      const w = await sb<EndWeek>(`/${sid.current}/end-week`, "POST");
      setView(w);
      if (w.changed) {
        setIsSplit(true); setMoved(""); setPhase({ k: "split", w });
        if (FREEZE !== null) { setSwell(Math.min(1, 1.3 - FREEZE)); setSplit(FREEZE); }
        else { await animate(0, 1, 700, setSwell); await animate(0, 1, 1800, setSplit); await animate(1, 0.3, 600, setSwell); }
        await nextOffer();
      } else setPhase({ k: "same", w });
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const advance = async () => {
    setBusy(true);
    try {
      const a = await sb<Advance>(`/${sid.current}/advance`, "POST", { weeks: 1 });
      setView(a); setWeek(a.to_week + 1);
      setBookings(a.weeks_run.at(-1)?.bookings ?? 0);
      setPhase({ k: "weeks" });
    } catch (e) {
      if (e instanceof SbError && e.body?.error === "end_of_sandbox") setPhase({ k: "fail", f: { kind: "error", text: "That is the end of this simulated season." } });
      else fail(e);
    } finally { setBusy(false); }
  };

  const enquiry = async () => {
    setBusy(true);
    try {
      const n = await sb<View & { headline: string; why: string }>(`/${sid.current}/enquiry`, "POST");
      setView(n); setPhase({ k: "woke", headline: n.headline, why: n.why });
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  // ---------------------------------------------------------------- derived
  const madinah = view?.rule?.rejections_by_city?.Madinah ?? 0;
  if (base.current === null && view?.rule) base.current = madinah;
  const before = base.current ?? 0;
  const need = view?.rule?.rejections_needed ?? 7;
  const salesCell = view?.team.find((h) => h.id === "cell_seasonal_sales");
  const salesAsleep = salesCell ? salesCell.status !== "active" : false;
  const sales: Pace = salesAsleep ? "asleep" : bookings === null || bookings > 15 ? "busy" : "quiet";
  const day = view ? dayOf(view.session.simulated_now) : "";
  const answered = tally.approved + tally.rejected;
  const stepAt = phase.k === "offer" ? (isSplit ? 2 : answered > 0 ? 1 : 0) : phase.k === "starting" ? 0
    : phase.k === "ending" ? 1 : phase.k === "split" || phase.k === "same" ? 2 : 3;
  const flow = phase.k === "offer" ? (isSplit ? "madinah" : "hotel") : phase.k === "split" ? "madinah" : phase.k === "weeks" || phase.k === "woke" ? (salesAsleep ? "none" : "sales") : "none";
  const calm = reduced() || phase.k === "starting" || phase.k === "fail";
  const hotelDesc = isSplit ? "Now leads two city helpers" : madinah >= need ? "Too many offers fixed by hand" : "Books hotels in both cities";
  const salesDesc = salesAsleep ? "Resting: no enquiries" : sales === "quiet" ? "Fewer bookings now" : "Sells the packages";

  return (
    <div className="grow">
      <div className="w">
        <nav>
          <a className="logo" href="./"><svg width="34" height="34" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 21L6 21A3 3 0 0 0 9 18A3 3 0 0 0 6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3A3 3 0 0 1 9 6A3 3 0 0 0 12 9A3 3 0 0 0 15 6A3 3 0 0 1 18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15A3 3 0 0 0 15 18A3 3 0 0 0 18 21L21 21" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" /><circle cx="3" cy="21" r="3" fill="#D9290F" /></svg><span>mycelium</span></a>
          <a className="l g-back" href="./">Back to the biryani shop</a>
        </nav>
        <header className="g-top">
          <p className="g-biz"><b>Noor Umrah Tours</b> <span>An example travel company · {view ? `Week ${week}, ${day}` : "simulated time"}</span></p>
          <Progress at={stepAt} />
        </header>
      </div>

      <main className={`g-main g-${phase.k}`}>
        <section className="g-act w" aria-live="polite">
          {phase.k === "starting" && <h1 className="g-h" ref={head} tabIndex={-1}>Opening your travel company…</h1>}

          {phase.k === "offer" && (
            <>
              <h1 className="g-h" ref={head} tabIndex={-1}>{answered === 0 ? "You run this travel company. Your hotel helper needs your answer." : isSplit && !postSplitAnswered ? "The Madinah helper's first offer." : "Next offer. Answer it, or move on."}</h1>
              {moved && <p className="g-moved" role="status">{moved}</p>}
              <div className="g-row">
                {offer ? (
                  <Slip o={offer} tag={`From ${offer.from_helper}`} low={offer.share_of_ask_pct < 80}>
                    <p className="gs-q">Would you send this offer to the hotel?</p>
                    <div className="gs-act">
                      <button className="gb gb-yes" disabled={busy} onClick={() => answer("approve")}>Send this offer</button>
                      <button className="gb gb-no" disabled={busy} onClick={() => answer("reject")}>Reject it</button>
                    </div>
                  </Slip>
                ) : <p className="g-sub">No more offers this week.</p>}
              </div>
            </>
          )}

          {phase.k === "ending" && <h1 className="g-h" ref={head} tabIndex={-1}>The weekly check is running…</h1>}

          {phase.k === "split" && (
            <>
              <h1 className="g-h" ref={head} tabIndex={-1}>Your hotel helper split in two: one for each city.</h1>
              <p className="g-sub">Madinah reached {atEnd.current} turned-down offers: {before} were on record before you started, and you turned down {Math.max(0, atEnd.current - before)}. Fixing them by hand now costs more than a specialist would.</p>
              <details className="g-rec"><summary>See the records</summary><p>{phase.w.why}</p></details>
            </>
          )}

          {phase.k === "same" && (
            <>
              <h1 className="g-h" ref={head} tabIndex={-1}>Nothing changed this week.</h1>
              <p className="g-sub">You sent {tally.approved} and rejected {tally.rejected}. Madinah has {atEnd.current} rejected offers; it needs {need}.</p>
              <details className="g-rec"><summary>See the records</summary><p>{phase.w.why}</p></details>
              <div className="g-next">
                <button className="gb gb-main" onClick={() => setPhase({ k: "offer" })}>Answer more offers</button>
                <button className="gb gb-ghost" onClick={start}>Start again</button>
              </div>
            </>
          )}

          {phase.k === "weeks" && (
            <>
              <h1 className="g-h" ref={head} tabIndex={-1}>{salesAsleep ? "Sales is resting. Nothing to sell, nothing spent." : bookings ? `Week ${week - 1}: ${bookings} bookings.` : `Week ${week - 1}: a quiet week.`}</h1>
              <p className="g-sub">{salesAsleep ? "Two quiet weeks in a row, so the engine let Package sales sleep. Its memory and settings are kept." : "The season is ending. Move forward and watch Package sales slow down."}</p>
              <div className="g-next">
                {salesAsleep
                  ? <button className="gb gb-main" disabled={busy} onClick={enquiry}>Send a new enquiry: wake Sales</button>
                  : <button className="gb gb-main" disabled={busy} onClick={advance}>{busy ? "Running the week…" : "Move one week forward"}</button>}
              </div>
            </>
          )}

          {phase.k === "woke" && (
            <>
              <h1 className="g-h" ref={head} tabIndex={-1}>{phase.headline}</h1>
              <p className="g-sub">{phase.why}</p>
              <div className="g-next">
                <button className="gb gb-main" onClick={start}>Try again and approve everything</button>
                <a className="gb gb-ghost" href="./">Go back to the biryani shop</a>
              </div>
            </>
          )}

          {phase.k === "fail" && (
            <>
              <h1 className="g-h" ref={head} tabIndex={-1}>{phase.f.kind === "busy" ? "Every sandbox place is taken right now." : phase.f.kind === "expired" ? "This sandbox has closed." : "Something went wrong."}</h1>
              <p className="g-sub">{phase.f.text}</p>
              <div className="g-next">
                <button className="gb gb-main" onClick={start}>{phase.f.kind === "busy" ? "Try again" : "Start a new sandbox"}</button>
                <a className="gb gb-ghost" href="./">Go back to the biryani shop</a>
              </div>
            </>
          )}
        </section>

        {phase.k === "offer" && (
        <section className="g-side" aria-label="Next step">
          {!isSplit && (
            <div className="g-meter">
              <p><b>{madinah} of {need}</b> rejected offers counted in Madinah. At {need}, the weekly check can give Madinah its own helper.</p>
              <div className="g-dots" aria-hidden="true">{Array.from({ length: need }, (_, i) => <i key={i} className={i < madinah ? "on" : ""} />)}</div>
            </div>
          )}
          <div className="g-next">
            {isSplit
              ? <button className={`gb ${postSplitAnswered || !offer ? "gb-main" : "gb-ghost"}`} disabled={busy} onClick={advance}>Move one week forward</button>
              : <button className={`gb ${answered > 0 ? "gb-main" : "gb-ghost"}`} disabled={busy} onClick={endWeek}>End the week: run the weekly check</button>}
            <span>{isSplit ? "Then watch the quieter weeks after the season." : answered > 0 ? `You have answered ${answered}. Keep going, or end the week now.` : "Answer an offer first. The weekly check counts your answers."}</span>
          </div>
        </section>
        )}

        <section className={`g-pic${["split", "same", "weeks", "woke"].includes(phase.k) ? " big" : ""}`} aria-label="Your team">
          <Thread pre={!isSplit && phase.k !== "split"} split={isSplit ? (phase.k === "split" ? split : 1) : 0}
            swell={isSplit ? (phase.k === "split" ? swell : 0.3) : Math.max(0, (madinah - 4) / 3) * 0.6}
            pile={isSplit && phase.k !== "split" ? 0 : madinah} sales={sales} flow={flow} calm={calm} hotelDesc={hotelDesc} salesDesc={salesDesc} />
        </section>

        {phase.k === "split" && phase.w.before_after && (
          <section className="g-ba w">
            <div>
              <h2>Before: one helper for both cities</h2>
              <Slip o={phase.w.before_after.before} tag="From Hotel booking" low><p className="gs-out">You rejected it.</p></Slip>
            </div>
            <div>
              <h2>After: the Madinah helper</h2>
              <Slip o={phase.w.before_after.after} tag={`From ${phase.w.before_after.after.from_helper}`}><p className="gs-out">Waiting for your answer.</p></Slip>
            </div>
            <div className="g-next g-ba-next">
              <button className="gb gb-main" onClick={() => setPhase({ k: "offer" })}>Answer the Madinah helper's offer</button>
              <span>Same city, new specialist. It knows Madinah prices only.</span>
            </div>
          </section>
        )}
      </main>
      <footer className="w g-foot">An example business with synthetic offers. Times are simulated. The rule and its limit are the real engine's.</footer>
    </div>
  );
}
