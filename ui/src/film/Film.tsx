import { Fragment, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import "./film.css";
import { decide, loadBusinesses, loadTeam, paymentsFinding, type Biz, type Helper, type Team } from "../team/data";
import { Player } from "./player";
import { FILM_KEY, HAS_SHOT, anchors, at, type Fmt, type Pt, type Shot } from "./manifest";
import { sound } from "./sound";

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
const q = new URLSearchParams(location.search);
const wantStill = () =>
  q.has("still") || matchMedia("(prefers-reduced-motion: reduce)").matches || !!(navigator as any).connection?.saveData;
const REASONS: Record<string, string[]> = {
  payout_reconciler: ["Not now", "Amount looks wrong", "I'll check first"], ratings_sleuth: ["Not now", "Wrong tone", "I'll check first"],
  procurement_haggler: ["Not now", "Price too low", "I'll check first"], council: ["Not now", "Too big a change", "I'll check first"],
};
const reasonsFor = (id: string) => REASONS[id] ?? ["Not now", "I'll check first"];
/** one short sentence for a name tag: cut by meaning, never with an ellipsis */
const brief = (s: string) => s
  .replace(/^Holding credit for (.+?), (₹[\d,.]+) overdue$/, "$1 owes $2")
  .replace(/^Countered (.+?) in (\w+) at (SAR [\d,.]+) a night$/, "$1, $3 a night")
  .replace(/^Suggests (\d+) portions for (.+)$/, "$1 portions for $2")
  .replace(/ across (\d+) orders$/, " on $1 orders");
const fmtOf = (w: number, h: number): Fmt => (w / h < 1.2 ? "tall" : "wide");
const tilt = (i: number) => ((i * 37) % 5 - 2) * 0.45;

/** words arrive one after the other, with a little weight */
function Words({ t, d = 0, step = 0.07 }: { t: string; d?: number; step?: number }) {
  return <>{t.split(" ").map((w, i) => <Fragment key={i}><span className="fl-w" style={{ animationDelay: `${d + i * step}s` }}>{w}</span>{" "}</Fragment>)}</>;
}

type Scr = "arrival" | "growing" | "team" | "helper";
type Step = "idle" | "busy" | "stamp" | "fold";
/** a camera move: scale around a point, and where that point should end up */
const cam = (from: Pt, to: Pt, s: number) => `translate(${to[0] - from[0] * s}px, ${to[1] - from[1] * s}px) scale(${s})`;

export function Film() {
  const [vp, setVp] = useState({ w: innerWidth, h: innerHeight });
  const [bizList, setBizList] = useState<Biz[] | null | undefined>(undefined);
  const [biz, setBiz] = useState<string | null>(q.get("b"));
  const [team, setTeam] = useState<Team | null>(null);
  // the Payments line needs evidence from a second request: it fills in after the first words are up
  const fillPay = (t: Team) => { const pay = t.helpers.find((h) => h.id === "payout_reconciler"); if (pay?.decisionId) void paymentsFinding(pay, pay.decisionId).then(() => setTeam({ ...t, helpers: [...t.helpers] })); };
  const [scr, setScr] = useState<Scr>(q.get("b") ? "team" : "arrival");
  const [open, setOpen] = useState(-1);
  const [shown, setShown] = useState(0);            // how many helper tags have arrived
  const [done, setDone] = useState<Record<string, string>>({});
  const [toast, setToast] = useState("");
  const [hold, setHold] = useState(false);   // while the yes clip plays, no words or tags sit on its picture
  const [step, setStep] = useState<Step>("idle");
  const [paperIn, setPaperIn] = useState(false);
  const [asking, setAsking] = useState(false);
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState(false);
  const [snd, setSnd] = useState(false);
  const [tick, setTick] = useState(0);
  const [, bump] = useState(0);
  const fmt = fmtOf(vp.w, vp.h);
  const phone = vp.w < 700;
  const root = useRef<HTMLDivElement>(null), camEl = useRef<HTMLDivElement>(null);
  const pl = useRef<Player>();
  const clip = useRef("cell"); const lock = useRef(false); const still = useRef(wantStill());
  const S = useCallback((c: string, fx?: number): Shot => ({ clip: c, fmt, fx: fx ?? 0.5 }), [fmt]);

  // ---------- the stage ----------
  useLayoutEffect(() => {
    const p = new Player(root.current!, still.current); pl.current = p; p.resize(innerWidth, innerHeight);
    const on = () => { setVp({ w: innerWidth, h: innerHeight }); p.resize(innerWidth, innerHeight); bump((n) => n + 1); };
    addEventListener("resize", on); return () => removeEventListener("resize", on);
  }, []);
  const camTo = (t: string, ms = 0, ease = "cubic-bezier(.4,0,.2,1)", origin = "0 0") => {
    const e = camEl.current!; e.style.transformOrigin = origin; e.style.transition = ms ? `transform ${ms}ms ${ease}` : "none"; e.style.transform = t;
  };
  const key = (h: Helper) => FILM_KEY[h.id];
  const hs = team?.helpers.filter((h) => key(h)) ?? [];
  const headPx = (k: string): Pt | undefined => { const a = anchors("team", fmt)[k]; const f = pl.current?.fit; return a && f ? at(f, a.head) : undefined; };

  // first shot: the cell (arrival) or, with ?b=, straight to the team
  useEffect(() => {
    const p = pl.current!; let dead = false;
    (async () => {
      if (biz) { const t = await loadTeam(biz); if (dead) return; setTeam(t); fillPay(t); await p.cut({ clip: "team", fmt }); clip.current = "team"; setShown(99); }
      else { await p.cut({ clip: "cell", fmt }); clip.current = "cell"; }
    })();
    loadBusinesses().then((l) => !dead && setBizList(l));
    return () => { dead = true; };
  }, []);
  // the window turned: same shot, the other format
  const lastFmt = useRef(fmt);
  useEffect(() => { if (lastFmt.current !== fmt) { lastFmt.current = fmt; void pl.current?.cut({ clip: clip.current, fmt }); } }, [fmt]);
  // quietly bring the likely next shots into the cache once the first one is on screen
  useEffect(() => { const id = setTimeout(() => void warm(["grow", "team", "payments"].map((c) => S(c))), 2500); return () => clearTimeout(id); }, [S]);

  // ---------- arrival → grow → team ----------
  const choose = async (b: Biz) => {
    if (lock.current) return;
    if (b.id !== "biryani") { location.href = `?view=team&b=${b.id}`; return; }   // checkpoint 2: Umrah shots
    lock.current = true; setBiz(b.id); setScr("growing"); sound.play("thread");
    const url = new URL(location.href); url.searchParams.set("b", b.id); history.replaceState({}, "", url);
    const tp = loadTeam(b.id).then((t) => { setTeam(t); fillPay(t); });
    const p = pl.current!; setShown(0);
    const when = still.current ? 0 : 2400;
    await p.playThen(S("grow"), S("team"), () => {
      const n = 7; for (let i = 1; i <= n; i++) setTimeout(() => setShown(i), when + i * 330);
    });
    clip.current = "team"; await tp; setShown(99); setScr("team"); lock.current = false;
  };

  // ---------- team → helper ----------
  const lastIdx = useRef(0);
  const openAt = async (i: number, push = true) => {
    const h = hs[i]; if (!h || lock.current) return; lock.current = true; lastIdx.current = i; setToast("");
    const p = pl.current!, k = key(h); setScr("helper"); setShown(0); sound.play("whoosh");
    if (push) history.pushState({ open: i }, "", location.href);
    const head = headPx(k) ?? [vp.w / 2, vp.h / 2];
    if (!still.current) { camTo(cam(head, head, 1.3), 450, "cubic-bezier(.5,0,.9,.5)", "0 0"); }
    const own = HAS_SHOT(k);
    const next = own ? p.prepare({ clip: k, fmt, fx: fmt === "wide" ? 0.12 : 0.5 }) : undefined;
    await sleep(still.current ? 0 : 450);
    if (own && next) {
      await p.present(await next); clip.current = k;
      const h2 = headPx2(k); camTo(cam(h2, h2, 1.16)); void camEl.current!.offsetWidth; camTo("none", still.current ? 0 : 550, "cubic-bezier(.2,.8,.2,1)");
    } else {   // no shot of its own yet: the team keeps moving, the camera carries the helper to the left
      const to: Pt = phone ? [vp.w * 0.5, vp.h * 0.24] : [vp.w * 0.27, vp.h * 0.46];
      camTo(cam(head, to, phone ? 2.3 : 2.1), still.current ? 0 : 600, "cubic-bezier(.2,.8,.2,1)");
    }
    setOpen(i); setStep("idle"); setAsking(false); setFailed(false); setNote("");
    await sleep(still.current ? 0 : 200); setPaperIn(true); lock.current = false;
  };
  const headPx2 = (k: string): Pt => { const a = anchors(k, fmt)[k]; const f = pl.current?.fit; return a && f ? at(f, a.head) : [vp.w * 0.27, vp.h * 0.4]; };

  const closeToTeam = async (viaClip?: Shot) => {
    const p = pl.current!, h = hs[open], k = h ? key(h) : "";
    lock.current = true; setPaperIn(false); setAsking(false);
    await sleep(still.current ? 0 : 320);
    const back = anchors("team", fmt)[k];
    if (!still.current) { camTo(cam([vp.w * 0.3, vp.h * 0.4], [vp.w * 0.3, vp.h * 0.4], 1.14), 400, "cubic-bezier(.5,0,.9,.5)"); await sleep(400); }
    setOpen(-1); setScr("team"); document.body.classList.remove("fl-lock");
    const team = S("team");
    const settle = () => { const pt = back && p.fit ? at(p.fit, back.head) : [vp.w / 2, vp.h / 2] as Pt; camTo(cam(pt, pt, 1.22)); void camEl.current!.offsetWidth; camTo("none", still.current ? 0 : 550, "cubic-bezier(.2,.8,.2,1)"); };
    if (viaClip) { setHold(true); setShown(0); await p.playThen(viaClip, team, () => settle()); setHold(false); for (let i = 1; i <= 7; i++) setTimeout(() => setShown(i === 7 ? 99 : i), still.current ? 0 : i * 110); } else { await p.cut(team); settle(); }
    clip.current = "team"; if (!viaClip) setShown(99); lock.current = false;
  };
  useEffect(() => {
    const pop = () => { if (open >= 0 && !(history.state?.open >= 0)) void closeToTeam(); };
    addEventListener("popstate", pop);
    const k = (e: KeyboardEvent) => { if (e.key === "Escape" && open >= 0 && !lock.current) back(); };
    addEventListener("keydown", k); return () => { removeEventListener("popstate", pop); removeEventListener("keydown", k); };
  });
  const back = () => { if (history.state?.open >= 0) history.back(); else void closeToTeam(); };

  // ---------- yes / no ----------
  const answer = async (h: Helper, yes: boolean, reason?: string) => {
    setStep("busy");
    try { await decide(h, yes, reason); } catch { setFailed(true); setStep("idle"); return; }
    setFailed(false);
    const text = yes ? (h.doneText ?? "Done.") : "Held. Nothing was sent, and your reason is kept with it.";
    const land = () => { setDone((d) => ({ ...d, [h.id]: yes ? "You said yes. Done." : "You said no. Held." })); setToast(yes ? text + " This is a demo, so nothing was really sent." : text); };
    if (yes) { setStep("stamp"); sound.play("stamp"); await sleep(still.current ? 0 : 700); setStep("fold"); await sleep(still.current ? 0 : 560); }
    else { setStep("fold"); await sleep(still.current ? 0 : 450); }
    land(); sound.play("coin");
    if (history.state?.open >= 0) history.replaceState({}, "", location.href);
    await closeToTeam(yes ? S("yes") : undefined);
  };

  // ---------- what the screens say ----------
  const next = hs.findIndex((h) => h.pending && !done[h.id]);
  const waiting = hs.filter((h) => h.pending && !done[h.id]).length;
  const fit = pl.current?.fit;
  const a = anchors("team", fmt);
  const cur = open >= 0 ? hs[open] : undefined;
  const title = scr === "arrival" ? "Two businesses. Pick one." : team ? `${team.company.replace(/ & /g, "\u00A0&\u00A0").replace(/ (\S+)$/, "\u00A0$1")}\u00A0team` : "\u00A0";
  const sub = toast || (scr === "growing" ? "Your team is growing." : waiting ? `One team. ${waiting} thing${waiting === 1 ? "" : "s"} ${waiting === 1 ? "waits" : "wait"} for your yes.` : "One team. Nothing waits for you.");
  const bright = scr !== "arrival";
  useEffect(() => { if (scr !== "team" || !phone || still.current) return; const id = setInterval(() => setTick((n) => n + 1), 4000); return () => clearInterval(id); }, [scr, phone]);
  const liveH = hs.length ? hs[tick % hs.length] : undefined;
  const toggleSound = () => { sound.on = !sound.on; setSnd(sound.on); sound.play("thread"); };

  // names go exactly under the feet; in each row the tags are narrowed and pushed apart so none touches another or leaves the screen
  const tagBoxes = (() => {
    if (!fit || !(scr === "team" || scr === "growing")) return [] as { h: Helper; i: number; left: number; top: number; w: number }[];
    const rows = new Map<number, { h: Helper; i: number; cx: number; fy: number }[]>();
    hs.forEach((h, i) => { const an = a[key(h)]; if (!an) return; const p = at(fit, an.feet); const r = Math.round(an.feet[1] * 20); (rows.get(r) ?? rows.set(r, []).get(r)!).push({ h, i, cx: p[0], fy: p[1] }); });
    const out: { h: Helper; i: number; left: number; top: number; w: number }[] = [];
    const M = phone ? 4 : 6, G = phone ? 2 : 5, base = phone ? 128 : fmt === "wide" ? Math.min(fit.w * 0.128, 210) : Math.min(fit.w * 0.24, 210);
    for (const row of rows.values()) {
      row.sort((x, y) => x.cx - y.cx);
      const w = Math.floor(Math.min(base, (vp.w - 2 * M - G * (row.length - 1)) / row.length));
      const L = row.map((t) => Math.max(M, Math.min(vp.w - w - M, t.cx - w / 2)));
      for (let k = 1; k < L.length; k++) L[k] = Math.max(L[k], L[k - 1] + w + G);
      for (let k = L.length - 2; k >= 0; k--) L[k] = Math.min(L[k], L[k + 1] - w - G);
      row.forEach((t, k) => {
        const an = a[key(t.h)]!; const off = fmt === "wide" ? fit.h * 0.045 : (an.feet[1] < 0.6 ? 0.012 : 0.01) * fit.h;
        out.push({ h: t.h, i: t.i, left: L[k], top: t.fy + off, w });
      });
    }
    return out;
  })();
  return (
    <main className={`fl ${fmt} ${phone ? "phone" : "desk"} ${bright ? "bright" : "dark"} scr-${scr} ${hold ? "hold" : ""}`} style={{ height: "100dvh" }}>
      <div className="fl-cam" ref={camEl}><div className="fl-vid" ref={root} /></div>

      <header className={`fl-head ${scr === "helper" ? "off" : ""}`} key={scr + (toast ? "t" : "")}>
        {scr !== "helper" && <>
          <h1><Words t={title} /></h1>
          {scr === "arrival" && bizList !== undefined && <p role="status"><Words t="Each has its own team of helpers. The data is made up." d={0.5} step={0.045} /></p>}
          {scr !== "arrival" && <p role="status" aria-live="polite"><Words t={sub} d={scr === "growing" ? 1.5 : 0.45} step={0.045} /></p>}
          {scr === "team" && next >= 0 && <button className="fl-main" key={hs[next].id + waiting} onClick={() => openAt(next)}><Words t={`Open ${hs[next].name}`} d={0.9} /></button>}
        </>}
      </header>

      {scr === "arrival" && bizList && (
        <nav className="fl-pick" aria-label="Pick a business">
          {bizList.map((b, i) => (
            <button key={b.id} className="fl-tag fl-biz" style={{ transform: `rotate(${i ? 0.8 : -0.8}deg)`, animationDelay: `${0.9 + i * 0.25}s` }} onClick={() => choose(b)}>
              <b><Words t={b.short} d={1 + i * 0.25} /></b><span>{b.line}</span>
            </button>
          ))}
        </nav>
      )}

      {(scr === "team" || scr === "growing") && fit && tagBoxes.map(({ h, i, left, top, w }) => (
        <button key={h.id} className={`fl-tag fl-helper ${i < shown ? "in" : ""} ${done[h.id] ? "is-done" : ""}`} aria-hidden={i >= shown} tabIndex={i < shown ? 0 : -1}
          style={{ left, top, width: w, ["--r" as string]: `${tilt(i)}deg`, ["--c" as string]: h.color }} onClick={() => openAt(i)}>
          <b><span className="fl-nm">{h.name}{h.pending && !done[h.id] && <i className="fl-dot" aria-label="waits for you" />}</span></b><span className="fl-l">{brief(done[h.id] ?? h.line)}</span>
        </button>
      ))}

      {scr === "team" && phone && liveH && (
        <p className="fl-live" key={liveH.id + tick}><b>{liveH.name}</b> {brief(done[liveH.id] ?? liveH.line)}</p>
      )}

      {cur && (
        <>
          <button className="fl-back" onClick={back} aria-label="Back to the team">‹ Back</button>
          <section className={`fl-pw ${paperIn ? "in" : ""} ${step === "fold" ? "fold" : ""}`} aria-label={`${cur.name}: details`}>
            <div className="fl-paper">
              <div className="fl-name"><i style={{ background: cur.color }} />{cur.name}</div>
              {!asking ? (<>
                <div className="fl-top">
                  <h2><Words t={cur.head ?? cur.line} d={0.15} step={0.09} /></h2>
                  {(cur.why ?? cur.found) && <p className="fl-why"><Words t={cur.why ?? cur.found!} d={0.5} step={0.04} /></p>}
                  {cur.suggests && !done[cur.id] && <p className="fl-act"><b>{cur.pending ? "Wants to:" : "Did:"}</b> <Words t={cur.suggests} d={0.9} step={0.035} /></p>}
                </div>
                {cur.pending && !done[cur.id]
                  ? <div className={`fl-btns ${step === "stamp" || step === "fold" ? "stamping" : ""}`}>
                      <button className="fl-yes" disabled={step !== "idle"} onClick={() => answer(cur, true)}>{step === "busy" ? "Sending…" : "Yes, do it"}</button>
                      <button className="fl-no" disabled={step !== "idle"} onClick={() => setAsking(true)}>No</button>
                      {failed && <span className="fl-fail" role="alert">That did not go through. Try again.</span>}
                      <div className={`fl-stamp ${step === "stamp" || step === "fold" ? "on" : ""}`} aria-hidden="true">Yes</div>
                    </div>
                  : <p className="fl-calm">{done[cur.id] ?? "Nothing waits for you here."}</p>}
                <div className="fl-small">
                  {cur.came && <p><b>What came in.</b> {cur.came}</p>}
                  {cur.mayNot.length > 0 && <p><b>It may not.</b> {cur.mayNot.join(" ")}</p>}
                </div>
              </>) : (<div className="fl-top">
                <h2>Why not?</h2>
                <p className="fl-why">Nothing is sent. A short reason helps {cur.name} next time.</p>
                <div className="fl-chips">{reasonsFor(cur.id).map((r) => <button key={r} onClick={() => answer(cur, false, note.trim() ? `${r}: ${note.trim()}` : r)}>{r}</button>)}</div>
                <label className="fl-note"><span>One line, if you like</span><input value={note} maxLength={140} onChange={(e) => setNote(e.target.value)} /></label>
                <button className="fl-no" onClick={() => answer(cur, false, note.trim() || "Not now")}>Skip</button>
              </div>)}
            </div>
          </section>
        </>
      )}

      <footer className="fl-foot"><span>Example company, made-up data.</span>
        <button className="fl-snd" onClick={toggleSound} aria-pressed={snd} aria-label={snd ? "Sound on" : "Sound off"}>
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z" fill="currentColor" />{snd ? <path d="M16 8c2 2 2 6 0 8M18.5 5.5c3.5 3.5 3.5 9.5 0 13" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" /> : <path d="M16 9l5 6M21 9l-5 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />}</svg>
        </button>
      </footer>
    </main>
  );
}

/** read the next shots into the browser cache, one at a time, at idle */
async function warm(shots: Shot[]) {
  const { videoUrl } = await import("./manifest");
  const c = (navigator as any).connection; if (c?.saveData) return;
  for (const s of shots) { const u = videoUrl(s); if (u) { try { await (await fetch(u, { priority: "low" } as RequestInit)).arrayBuffer(); } catch { /* ignore */ } } await sleep(300); }
}
