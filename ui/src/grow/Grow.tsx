// "Run a different business": a judge answers hotel offers for an example Umrah travel company,
// ends the week, and the engine decides whether the hotel helper splits into city specialists.
// Step 1 (this file): still moments rendered from the recorded engine answers (?view=grow&still=offer|split|same).
import { useEffect, useState, type ReactNode } from "react";
import "../front/front.css";
import "./grow.css";

type Check = { name: string; label: string; value: number; limit: number; passed: boolean };
type Rule = {
  state: string; sentence: string; city_counted: string; rejections_counted: number; rejections_needed: number;
  count_line: string; rejections_by_city: Record<string, number>; why_this_city: string; history_note: string;
  main: Check; checks: Check[]; window: { from: string; to: string; note: string };
};
type Offer = {
  offer_id: string; when: string; currency: string; city: string; distance: string;
  hotel_asked_per_night: number; our_offer_per_night: number; share_of_ask_pct: number; from_helper: string;
  outcome?: string; owner_said?: string;
};
type Helper = { id: string; name: string; status: string };
type EndWeek = {
  simulated_now: string; changed: boolean; headline: string; why: string; engine_reason?: string;
  evolution: { kind: string; status: string; checks: Check[] }[];
  before_after?: { before: Offer; after: Offer; note: string };
  team?: Helper[];
};
type Step = { step: string; request: string; status: number; ms: number; response: any };

export type Moment =
  | { kind: "offer"; team: Helper[]; rule: Rule; before: number; offer: Offer; now: string }
  | { kind: "split"; team: Helper[]; rule: Rule; before: number; week: EndWeek }
  | { kind: "same"; team: Helper[]; rule: Rule; before: number; week: EndWeek };

const sar = (n: number) => `SAR ${Math.round(n).toLocaleString("en-IN")}`;
const plainTime = (s: string) => s.replace(/\s*\(simulated\)/, "");
const cityHelper = (name: string) => name.replace(/\s*\(team lead\)/, "");

/** Build a still moment from the recorded sample runs (the same answers the live engine gives). */
async function loadStill(which: string): Promise<Moment> {
  const split = (await import("../../../docs/samples/sandbox-split.json")).default as { steps: Step[] };
  const same = (await import("../../../docs/samples/sandbox-nosplit.json")).default as { steps: Step[] };
  const start = split.steps[0].response;
  const city = start.rule.city_counted as string;
  const before = start.rule.rejections_by_city[city] as number;
  if (which === "split") {
    const wk = split.steps.find((s) => s.request.includes("/end-week"))!.response as EndWeek;
    const lastRule = [...split.steps].reverse().find((s) => s.request.includes("/answer"))!.response.rule as Rule;
    return { kind: "split", team: wk.team ?? start.team, rule: lastRule, before, week: wk };
  }
  if (which === "same") {
    const s0 = same.steps[0].response;
    const wk = same.steps.find((s) => s.request.includes("/end-week"))!.response as EndWeek;
    const lastRule = [...same.steps].reverse().find((s) => s.request.includes("/answer"))?.response.rule ?? s0.rule;
    return { kind: "same", team: s0.team, rule: lastRule, before: s0.rule.rejections_by_city[city], week: wk };
  }
  // The offer moment: one rejection in, the third offer on screen (6 of 7).
  const answers = split.steps.filter((s) => s.request.includes("/answer"));
  const offers = split.steps.filter((s) => s.request.includes("/offer"));
  return {
    kind: "offer", team: start.team, rule: answers[1].response.rule, before,
    offer: offers[2].response.offer, now: answers[1].response.simulated_now,
  };
}

/* ---------- the team, joined by the red thread ---------- */

function Team({ team, split }: { team: Helper[]; split: boolean }) {
  const lead = team.find((h) => h.name.startsWith("Coordinator"));
  const kids = team.filter((h) => h.name.startsWith("Hotel booking ·"));
  const others = team.filter((h) => h !== lead && !h.name.startsWith("Hotel booking"));
  const row = (h: Helper | undefined, sub: string, extra = "") =>
    h && (
      <li className={`gt-node ${extra}`} key={h.id}>
        <b>{cityHelper(h.name)}</b>
        <span>{sub}</span>
      </li>
    );
  return (
    <section className="gt" aria-label="The team">
      <p className="gt-cap">Your team · {team.length} helpers</p>
      <div className="gt-lead">{lead ? cityHelper(lead.name) : "Coordinator"}<span>Shares out the work</span></div>
      <ul className="gt-list">
        {row(others.find((h) => h.name.startsWith("Visa")), "Checks visa papers")}
        <li className={`gt-node gt-hotel ${split ? "is-split" : ""}`}>
          <b>Hotel booking</b>
          <span>{split ? "Now hands city work to two specialists" : "One helper for Makkah and Madinah"}</span>
          {split && (
            <ul className="gt-kids">
              {kids.map((k) => (
                <li className="gt-node gt-new" key={k.id}>
                  <b>{k.name.replace("Hotel booking · ", "")}</b>
                  <span>Hotel offers in {k.name.replace("Hotel booking · ", "")} only</span>
                </li>
              ))}
            </ul>
          )}
        </li>
        {row(others.find((h) => h.name.startsWith("Package")), "Answers new enquiries")}
      </ul>
    </section>
  );
}

/* ---------- counter: 6 of 7 ---------- */

function Counter({ rule, before }: { rule: Rule; before: number }) {
  const n = rule.rejections_counted, need = rule.rejections_needed;
  return (
    <div className="gc">
      <div className="gc-dots" role="img" aria-label={`${n} of ${need}`}>
        {Array.from({ length: need }, (_, i) => (
          <i key={i} className={i < Math.min(before, n) ? "on" : i < n ? "on yours" : ""} />
        ))}
      </div>
      <p className="gc-line"><b>{n} of {need}</b> rejected offers in {rule.city_counted} this week</p>
      <p className="gc-sub">
        {before} were on record before you arrived{n > before ? `, ${n - before} ${n - before === 1 ? "is" : "are"} yours` : ""}.
        {" "}At {need}, the team checks whether {rule.city_counted} needs its own helper.
      </p>
    </div>
  );
}

/* ---------- an offer card ---------- */

function OfferCard({ o, tag, children }: { o: Offer; tag?: string; children?: ReactNode }) {
  return (
    <article className="go-card">
      <p className="go-from">{tag ?? `From ${cityHelper(o.from_helper)}`}</p>
      <p className="go-where">{o.city} · a hotel {o.distance}</p>
      <p className="go-ask">The hotel asks <b>{sar(o.hotel_asked_per_night)}</b> a night.</p>
      <p className="go-ours">Your helper offers <b>{sar(o.our_offer_per_night)}</b>.</p>
      <p className="go-pct">That is {o.share_of_ask_pct}% of what the hotel asks.</p>
      {children}
    </article>
  );
}

function Details({ rule, week }: { rule: Rule; week?: EndWeek }) {
  const checks = week?.evolution[0]?.checks ?? rule.checks;
  return (
    <details className="gd">
      <summary>See the records</summary>
      <p>The business is an example and time here is simulated. These are the engine's own values.</p>
      {week && <p className="gd-mono">{week.engine_reason ?? week.why}</p>}
      <table>
        <tbody>
          {checks.map((c) => (
            <tr key={c.name}><td>{c.label}</td><td className="n">{c.value}</td><td className="n">limit {c.limit}</td><td>{c.passed ? "met" : "not met"}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="gd-mono">{rule.window.note} {rule.why_this_city}</p>
    </details>
  );
}

/* ---------- the page ---------- */

export function Grow() {
  const [m, setM] = useState<Moment | null>(null);
  const still = new URLSearchParams(location.search).get("still") ?? "offer";
  useEffect(() => { void loadStill(still).then(setM); }, [still]);
  useEffect(() => { document.title = "Noor Umrah Tours · mycelium"; }, []);

  return (
    <div className="grow">
      <div className="w">
        <nav>
          <a className="logo" href="./"><svg width="34" height="34" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 21L6 21A3 3 0 0 0 9 18A3 3 0 0 0 6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3A3 3 0 0 1 9 6A3 3 0 0 0 12 9A3 3 0 0 0 15 6A3 3 0 0 1 18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15A3 3 0 0 0 15 18A3 3 0 0 0 18 21L21 21" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" /><circle cx="3" cy="21" r="3" fill="#D9290F" /></svg><span>mycelium</span></a>
          <span className="g-biz">Noor Umrah Tours <small>An example business. Time here is simulated.</small></span>
        </nav>
        {!m ? <p className="g-wait">Loading…</p> : (
          <main className={`g-main g-${m.kind}`}>
            <Team team={m.team} split={m.kind === "split"} />
            <section className="g-stage" aria-live="polite">
              {m.kind === "offer" && (
                <>
                  <p className="g-eyebrow">You are the owner · {plainTime(m.now)}</p>
                  <h1 className="g-h">Would you send this offer?</h1>
                  <OfferCard o={m.offer}>
                    <div className="go-act"><button className="yes">Approve</button><button className="g-rej">Reject</button></div>
                  </OfferCard>
                  <Counter rule={m.rule} before={m.before} />
                  <div className="g-end"><button className="g-endbtn">End the week</button><span>The team runs its weekly check.</span></div>
                </>
              )}
              {m.kind === "split" && m.week.before_after && (
                <>
                  <p className="g-eyebrow">End of the week · {plainTime(m.week.simulated_now)}</p>
                  <h1 className="g-h">Madinah now has its own helper.</h1>
                  <p className="g-why">
                    {m.rule.rejections_counted} offers in {m.rule.city_counted} were turned down this week. Fixing them by hand
                    now costs more than a second helper, so the hotel helper split in two: one for Makkah, one for Madinah.
                  </p>
                  <div className="g-ba">
                    <OfferCard o={m.week.before_after.before} tag="Before · one helper for both cities">
                      <p className="go-res rej">You rejected it: “{m.week.before_after.before.owner_said}”</p>
                    </OfferCard>
                    <OfferCard o={m.week.before_after.after} tag="After · the new Madinah helper">
                      <p className="go-res">Waiting for your answer</p>
                    </OfferCard>
                  </div>
                  <p className="g-note">New helpers start by suggesting only. You decide when they may do more.</p>
                </>
              )}
              {m.kind === "same" && (
                <>
                  <p className="g-eyebrow">End of the week · {plainTime(m.week.simulated_now)}</p>
                  <h1 className="g-h">Nothing changed this week.</h1>
                  <p className="g-why">
                    You approved the offers, so {m.rule.city_counted} still has {m.rule.rejections_counted} rejected offers and the
                    rule needs {m.rule.rejections_needed}. One helper for both cities is still the cheaper way, so the team stays as it is.
                  </p>
                  <Counter rule={m.rule} before={m.before} />
                  <p className="g-note">This is the same check that splits the helper. It only acts when the work calls for it.</p>
                  <div className="g-end"><button className="g-endbtn">Answer more offers</button></div>
                </>
              )}
              <Details rule={m.rule} week={m.kind === "offer" ? undefined : m.week} />
            </section>
          </main>
        )}
      </div>
    </div>
  );
}
