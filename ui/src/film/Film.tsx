import { Fragment, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import "./film.css";
import { decide, loadBusinesses, loadTeam, paymentsFinding, type Biz, type Helper, type Team } from "../team/data";
import { Player } from "./player";
import { videoUrl, FILM_KEY, HAS_SHOT, anchors, at, type Fmt, type Pt, type Shot } from "./manifest";
import { sound } from "./sound";

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
const q = new URLSearchParams(location.search);
const wantStill = () =>
  q.has("still") || matchMedia("(prefers-reduced-motion: reduce)").matches || !!(navigator as any).connection?.saveData;
const REASONS: Record<string, string[]> = {
  visa_desk: ["Not now", "A paper looks wrong", "I'll check first"], hotels_desk: ["Not now", "Rate still too high", "I'll check first"], seasonal_sales: ["Not now", "Wrong package", "I'll check first"],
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
const GROW = (b: string) => (b === "umrah" ? "ugrow" : "grow");
const SB = "api/sandbox";
const sbCall = async (path: string, method = "GET", body?: unknown) => {
  const r = await fetch(`${SB}${path}`, { method, headers: body ? { "content-type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({})); if (!r.ok) throw Object.assign(new Error("sandbox"), { status: r.status }); return j as any;
};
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
  const [weekMsg, setWeekMsg] = useState("");
  const [week, setWeek] = useState<"idle" | "run" | "split" | "same" | "busy" | "fail">("idle");
  const tc = useRef("team");   // the team shot now: team, or uteam / uteam2 for the travel company
  const baseTeam = useRef<Team | null>(null); const sid = useRef("");
  const [, bump] = useState(0);
  const fmt = fmtOf(vp.w, vp.h);
  const phone = vp.w < 700 || fmt === "tall";
  const root = useRef<HTMLDivElement>(null), camEl = useRef<HTMLDivElement>(null);
  const pl = useRef<Player>();
  const clip = useRef("cell"); const lock = useRef(false); const still = useRef(wantStill());
  const S = useCallback((c: string, fx?: number): Shot => ({ clip: c, fmt, fx: fx ?? 0.5 }), [fmt]);

  // ---------- the stage ----------
  useLayoutEffect(() => {
    const p = new Player(root.current!, still.current); pl.current = p; (window as any).__fit = () => p.fit; p.resize(innerWidth, innerHeight);
    const on = () => { setVp({ w: innerWidth, h: innerHeight }); p.resize(innerWidth, innerHeight); bump((n) => n + 1); };
    addEventListener("resize", on); return () => removeEventListener("resize", on);
  }, []);
  const camTo = (t: string, ms = 0, ease = "cubic-bezier(.4,0,.2,1)", origin = "0 0") => {
    const e = camEl.current!; e.style.transformOrigin = origin; e.style.transition = ms ? `transform ${ms}ms ${ease}` : "none"; e.style.transform = t;
  };
  const key = (h: Helper) => FILM_KEY[h.id];
  const hs = team?.helpers.filter((h) => key(h)) ?? [];
  const headPx = (k: string): Pt | undefined => { const a = anchors(tc.current, fmt)[k]; const f = pl.current?.fit; return a && f ? at(f, a.head) : undefined; };

  // first shot: the cell (arrival) or, with ?b=, straight to the team
  useEffect(() => {
    const p = pl.current!; let dead = false;
    (async () => {
      if (biz) { const t = await loadTeam(biz); if (dead) return; tc.current = biz === "umrah" ? "uteam" : "team"; setTeam(t); fillPay(t); await p.cut({ clip: tc.current, fmt }); clip.current = tc.current; setShown(99); setScr("team"); }
      else { await p.cut({ clip: "cell", fmt }); clip.current = "cell"; }
    })();
    loadBusinesses().then((l) => !dead && setBizList(l));
    return () => { dead = true; };
  }, []);
  // the window turned: same shot, the other format
  const lastFmt = useRef(fmt);
  useEffect(() => { if (lastFmt.current !== fmt) { lastFmt.current = fmt; void pl.current?.cut({ clip: clip.current, fmt }); } }, [fmt]);
  // quietly bring the likely next shots into the cache once the first one is on screen
  useEffect(() => { const id = setTimeout(() => void warm((biz === "umrah" ? ["ugrow", "uteam", "visas"] : [biz ? "team" : "grow", "team", "payments"]).map((c) => S(c))), 2500); return () => clearTimeout(id); }, [S]);

  // ---------- arrival → grow → team ----------
  const grow = async (b: Biz) => {
    setBiz(b.id); setScr("growing"); sound.play("thread"); setTeam(null); setOpen(-1); setDone({}); setToast(""); setWeek("idle"); setWeekMsg("");
    const url = new URL(location.href); url.searchParams.set("b", b.id); history.replaceState({}, "", url);
    const tp = loadTeam(b.id).then((t) => { setTeam(t); fillPay(t); return t; });
    const p = pl.current!; setShown(0); const um = b.id === "umrah"; tc.current = um ? "uteam" : "team";
    const when = still.current ? 0 : 2400;
    await p.playThen(S(GROW(b.id)), S(tc.current), () => {
      const n = um ? 3 : 7; for (let i = 1; i <= n; i++) setTimeout(() => setShown(i), when + i * 330);
    });
    clip.current = tc.current; await tp; setShown(99); setScr("team"); lock.current = false;
  };
  const choose = async (b: Biz) => { if (lock.current) return; lock.current = true; await grow(b); };
  /** switching: the team shrinks into its cell, then the other business grows from it */
  const switchTo = async (b: Biz) => {
    if (lock.current || scr !== "team") return; lock.current = true; giveBack(); setShown(0); setHold(true); sound.play("whoosh");
    await pl.current!.playThen(S("shrink"), S("cell"), () => {});
    clip.current = "cell"; setHold(false); await grow(b);
  };
  const giveBack = () => { if (sid.current) void fetch(`${SB}/${sid.current}`, { method: "DELETE", keepalive: true }).catch(() => {}); sid.current = ""; };
  useEffect(() => { addEventListener("pagehide", giveBack); return () => { removeEventListener("pagehide", giveBack); giveBack(); }; }, []);

  // ---------- Umrah: run a week in a private copy; when the real split happens, the film plays it ----------
  const runWeek = async () => {
    if (!team || week === "run" || lock.current) return; lock.current = true;
    baseTeam.current = team; setWeek("run"); setWeekMsg("Starting your own copy of the team.");
    try {
      let rule: any; let w: any;
      for (let attempt = 0; attempt < 2; attempt++) {
        try {
          const st = await sbCall("/umrah/start", "POST");
          if (st.status === "busy" || st.status === "unavailable") { setWeek("busy"); return; }
          sid.current = st.session.id; let n = 0; rule = st.rule;
          for (let k = 0; k < 16; k++) {
            const o = await sbCall(`/${sid.current}/offer`);
            if (o.status === "no_more_offers" || !o.offer) break;
            const a = await sbCall(`/${sid.current}/answer`, "POST", { offer_id: o.offer.offer_id, decision: "reject" }); n++;
            setWeekMsg(`A week is running. Hotels sent ${n} offer${n === 1 ? "" : "s"}, each one low. You said no.`);
            await sleep(still.current ? 0 : 450);
            rule = a.rule ?? rule; if (a.rule?.state === "can_split") break;
          }
          w = await sbCall(`/${sid.current}/end-week`, "POST");
          break;
        } catch (e: any) {
          if (e?.status === 410 && attempt === 0) { sid.current = ""; continue; }
          throw e;
        }
      }
      if (!w.changed) { setWeek("same"); setWeekMsg("The week is over. Nothing changed: the team is the right size for now."); return; }
      const hs0 = team.helpers; const at0 = hs0.findIndex((h) => h.id === "hotels_desk"); const base = hs0[at0];
      const after = w.before_after?.after; const city = after?.city ?? "Madinah";
      const sentence = `${rule.rejections_counted} ${city} offers were turned down in a week. That is the rule's limit, so Hotels split into one helper for each city.`;
      if (!base) { setWeek("split"); setWeekMsg(sentence); return; }
      const mk = (c: string, color: string, line: string): Helper => ({ ...base, id: "hotels_" + c.toLowerCase(), name: c === "Makkah" ? "Hotels Makkah" : "Hotels Madinah", color, line, head: line, why: `Split from Hotels in your own copy. It handles ${c} offers only.`, did: undefined, suggests: undefined, pending: false, decisionId: undefined, came: undefined, found: undefined });
      const lines = { Makkah: "Takes the Makkah offers", Madinah: after ? `Countered at SAR ${Number(after.our_offer_per_night).toLocaleString("en-US", { minimumFractionDigits: 2 })} a night in Madinah` : "Takes the Madinah offers" };
      const split: Team = { ...team, helpers: [...hs0.slice(0, at0), mk("Makkah", "#7E2F62", lines.Makkah), mk("Madinah", "#4F1A3C", lines.Madinah), ...hs0.slice(at0 + 1)] };
      setWeekMsg("Hotels is dividing."); setShown(0); setHold(true); sound.play("coin");
      const p = pl.current!; tc.current = "uteam2";
      await p.playThen(S("usplit"), S("uteam2"), () => {});
      clip.current = "uteam2"; setTeam(split); setWeek("split"); setWeekMsg(sentence); setHold(false);
      for (let i = 1; i <= split.helpers.length; i++) setTimeout(() => setShown(i === split.helpers.length ? 99 : i), still.current ? 0 : i * 220);
    } catch (e: any) { setWeek(e?.status === 409 || e?.status === 410 ? "busy" : "fail"); setWeekMsg(""); }
    finally { lock.current = false; }
  };
  const undoWeek = async () => {
    if (lock.current) return; lock.current = true; giveBack(); setShown(0);
    tc.current = "uteam"; await pl.current!.cut(S("uteam")); clip.current = "uteam";
    if (baseTeam.current) setTeam(baseTeam.current); setWeek("idle"); setWeekMsg(""); setShown(99); lock.current = false;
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
    const back = anchors(tc.current, fmt)[k] ?? anchors(tc.current, fmt)[hs[open] ? key(hs[open]) : ""];
    if (!still.current) { camTo(cam([vp.w * 0.3, vp.h * 0.4], [vp.w * 0.3, vp.h * 0.4], 1.14), 400, "cubic-bezier(.5,0,.9,.5)"); await sleep(400); }
    setOpen(-1); setScr("team"); document.body.classList.remove("fl-lock");
    const team = S(tc.current);
    const settle = () => { const pt = back && p.fit ? at(p.fit, back.head) : [vp.w / 2, vp.h / 2] as Pt; camTo(cam(pt, pt, 1.22)); void camEl.current!.offsetWidth; camTo("none", still.current ? 0 : 550, "cubic-bezier(.2,.8,.2,1)"); };
    if (viaClip) { setHold(true); setShown(0); await p.playThen(viaClip, team, () => settle()); setHold(false); for (let i = 1; i <= hs.length; i++) setTimeout(() => setShown(i === hs.length ? 99 : i), still.current ? 0 : i * 110); } else { await p.cut(team); settle(); }
    clip.current = tc.current; if (!viaClip) setShown(99); lock.current = false;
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
    await closeToTeam(yes ? S("yes") : S("no"));
  };

  // ---------- what the screens say ----------
  const next = hs.findIndex((h) => h.pending && !done[h.id]);
  const waiting = hs.filter((h) => h.pending && !done[h.id]).length;
  const fit = pl.current?.fit;
  const a = anchors(tc.current, fmt);
  const cur = open >= 0 ? hs[open] : undefined;
  const bizName = bizList?.find((x) => x.id === biz)?.name ?? team?.company;
  const title = scr === "arrival" ? "Two businesses. Pick one." : bizName ? bizName.replace(/ /g, "\u00A0") : "\u00A0";
  const sub = weekMsg || toast || (scr === "growing" ? "Your team is growing." : waiting ? `One team. ${waiting} thing${waiting === 1 ? "" : "s"} ${waiting === 1 ? "waits" : "wait"} for your yes.` : "One team. Nothing waits for you.");
  // keyboard: focus moves with the screen (Yes when the paper opens, the first reason when asked, the helper you came from on return)
  const lastOpen = useRef(-1); const kb = useRef(false);
  useEffect(() => { const k = () => { kb.current = true; }, m = () => { kb.current = false; }; addEventListener("keydown", k); addEventListener("pointerdown", m); return () => { removeEventListener("keydown", k); removeEventListener("pointerdown", m); }; }, []);
  useEffect(() => {
    if (open >= 0) { lastOpen.current = open; const id = setTimeout(() => kb.current && ((document.querySelector(asking ? ".fl-chips button" : ".fl-yes") ?? document.querySelector(".fl-back")) as HTMLElement | null)?.focus({ preventScroll: true }), 650); return () => clearTimeout(id); }
    if (scr === "team" && lastOpen.current >= 0) { const i = lastOpen.current; lastOpen.current = -1; const id = setTimeout(() => kb.current && (document.querySelectorAll(".fl-helper")[i] as HTMLElement | undefined)?.focus({ preventScroll: true }), 300); return () => clearTimeout(id); }
  }, [open, asking, scr]);
  const bright = scr !== "arrival";
  useEffect(() => { if (scr !== "team" || !phone || still.current) return; const id = setInterval(() => setTick((n) => n + 1), 4000); return () => clearInterval(id); }, [scr, phone]);
  const liveH = hs.length ? hs[tick % hs.length] : undefined;
  const other = bizList?.find((b) => b.id !== biz);
  const toggleSound = () => { sound.on = !sound.on; setSnd(sound.on); sound.play("thread"); };

  // names go exactly under the feet; in each row the tags are narrowed and pushed apart so none touches another or leaves the screen
  const tagBoxes = (() => {
    if (!fit || !(scr === "team" || scr === "growing")) return [] as { h: Helper; i: number; left: number; top: number; w: number }[];
    const rows = new Map<number, { h: Helper; i: number; cx: number; fy: number }[]>();
    hs.forEach((h, i) => { const an = a[key(h)]; if (!an) return; const p = at(fit, an.feet); const r = Math.round(an.feet[1] * 20); (rows.get(r) ?? rows.set(r, []).get(r)!).push({ h, i, cx: p[0], fy: p[1] }); });
    const out: { h: Helper; i: number; left: number; top: number; w: number }[] = [];
    const M = phone ? 4 : 6, G = phone ? 2 : 5, base0 = phone ? 128 : fmt === "wide" ? Math.min(fit.w * 0.128, 210) : Math.min(fit.w * 0.24, 210);
    for (const row of rows.values()) {
      row.sort((x, y) => x.cx - y.cx);
      const base = phone ? (row.length >= 4 ? 76 : 150) : base0;
      const w = Math.floor(Math.min(base, (vp.w - 2 * M - G * (row.length - 1)) / row.length));
      const L = row.map((t) => Math.max(M, Math.min(vp.w - w - M, t.cx - w / 2)));
      for (let k = 1; k < L.length; k++) L[k] = Math.max(L[k], L[k - 1] + w + G);
      L[L.length - 1] = Math.min(L[L.length - 1], vp.w - w - M);
      for (let k = L.length - 2; k >= 0; k--) L[k] = Math.min(L[k], L[k + 1] - w - G);
      row.forEach((t, k) => {
        const an = a[key(t.h)]!; const off = fmt === "wide" ? fit.h * 0.056 : (an.feet[1] < 0.6 ? 0.03 : 0.034) * fit.h;
        const kk = key(t.h);   // a thread of the shot runs through the end of one name on phones: step the name aside
        const nudge = !phone ? 0 : tc.current === "team" && kk === "payments" ? -0.065 * fit.w : tc.current === "uteam2" ? (kk === "visas" ? -0.1 : kk === "sales" ? 0.1 : 0) * fit.w : 0;
        out.push({ h: t.h, i: t.i, left: Math.max(M, L[k] + nudge), top: t.fy + off, w });
      });
    }
    return out;
  })();
  return (
    <main className={`fl ${fmt} ${phone ? "phone" : "desk"} ${bright ? "bright" : "dark"} scr-${scr} ${hold ? "hold" : ""}`} style={{ height: "100dvh" }}>
      <div className="fl-cam" ref={camEl}><div className="fl-vid" ref={root} /></div>

      <header className={`fl-head ${scr === "helper" ? "off" : ""}`} key={scr + (toast ? "t" : "") + (week === "split" ? "s" : "")}>
        {scr !== "helper" && <>
          <h1><Words t={title} /></h1>
          {scr === "arrival" && bizList !== undefined && <p role="status"><Words t="Each has its own team of helpers. The data is made up." d={0.5} step={0.045} /></p>}
          {scr !== "arrival" && <p role="status" aria-live="polite"><Words t={sub} d={scr === "growing" ? 1.5 : 0.45} step={0.045} /></p>}
          {scr === "team" && next >= 0 && !phone && <button className="fl-main" key={hs[next].id + waiting} onClick={() => openAt(next)}>{`Open ${hs[next].name}`}</button>}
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

      <nav className={`fl-links ${scr === "team" ? "" : "off"}`} aria-label="More">
        {scr === "team" && phone && liveH && (
  <p className="fl-live" key={liveH.id + tick}><b>{liveH.name}</b> {brief(done[liveH.id] ?? liveH.line)}</p>
        )}
        {scr === "team" && phone && next >= 0 && <button className="fl-main" key={hs[next].id + waiting} onClick={() => openAt(next)}>{`Open ${hs[next].name}`}</button>}
        {scr === "team" && biz === "umrah" && (week === "idle" || week === "busy" || week === "fail") && <button className="fl-link" onClick={runWeek}>Run a week in your own copy</button>}
        {scr === "team" && week === "split" && <button className="fl-link" onClick={undoWeek}>Undo, back to the original team</button>}
        {scr === "team" && other && week !== "run" && <button className="fl-link" onClick={() => switchTo(other)}>{biz === "umrah" ? `Switch to ${other.short}` : "See a team split in the travel company"}</button>}
      </nav>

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
                  {cur.mayNot.length > 0 && <p><b>It may not.</b> {(phone ? cur.mayNot.slice(0, 1) : cur.mayNot).join(" ")}</p>}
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

      <footer className="fl-foot">
        <span className="fl-foot-l">
          <span>Example company, made-up data.</span>
          <a className="fl-onboard" href="?view=onboard">Bring your company →</a>
        </span>
        <button className="fl-snd" onClick={toggleSound} aria-pressed={snd} aria-label={snd ? "Sound on" : "Sound off"}>
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z" fill="currentColor" />{snd ? <path d="M16 8c2 2 2 6 0 8M18.5 5.5c3.5 3.5 3.5 9.5 0 13" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" /> : <path d="M16 9l5 6M21 9l-5 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />}</svg>
        </button>
      </footer>
    </main>
  );
}

/** read the next shots into the browser cache, one at a time, at idle */
async function warm(shots: Shot[]) {
  const c = (navigator as any).connection; if (c?.saveData || /2g|3g/.test(c?.effectiveType ?? "") || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  for (const s of shots) { const u = videoUrl(s); if (u) { try { await (await fetch(u, { priority: "low" } as RequestInit)).arrayBuffer(); } catch { /* ignore */ } } await sleep(300); }
}
