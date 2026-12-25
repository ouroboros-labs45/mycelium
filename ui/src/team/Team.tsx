import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import "./team.css";
import { decide, loadBusinesses, loadTeam, paymentsFinding, type Biz, type Helper, type Team as TeamData } from "./data";
import { chooseLayout, layout, type Layout } from "./layout";
import type { Scene } from "./scene";

const stillMode = () =>
  new URLSearchParams(location.search).has("still") || matchMedia("(prefers-reduced-motion: reduce)").matches || (navigator.hardwareConcurrency ?? 4) <= 2;
const REASONS: Record<string, string[]> = {
  payout_reconciler: ["Not now", "Amount looks wrong", "I'll check first"], ratings_sleuth: ["Not now", "Wrong tone", "I'll check first"],
  procurement_haggler: ["Not now", "Price too low", "I'll check first"], visa_desk: ["Not now", "Papers need a look", "I'll check first"],
  council: ["Not now", "Too big a change", "I'll check first"],
};
const norm = (x?: string) => (x ?? "").toLowerCase().replace(/[^a-z0-9₹.]+/g, " ").trim();
const dup = (h: Helper) => { const f = norm(h.found); return !f || [h.head, h.why, h.line].some((x) => { const n = norm(x); return n && (f === n || f.includes(n) || n.includes(f)); }); };
const reasonsFor = (id: string) => REASONS[id] ?? ["Not now", "I'll check first"];
const firstSentence = (s: string) => { const m = /^(.{20,90}?[.!])(\s|$)/.exec(s); return m ? m[1] : s.length > 90 ? s.slice(0, 87) + "…" : s; };

type Step = "idle" | "busy" | "stamp" | "fold";

export function Team() {
  const [bizList, setBizList] = useState<Biz[] | null | undefined>(undefined);   // undefined: asking, null: single-business server
  const [biz, setBiz] = useState<string | null>(new URLSearchParams(location.search).get("b"));   // null: still choosing
  const [team, setTeam] = useState<TeamData | null>(null);
  const [err, setErr] = useState(false);
  const [vp, setVp] = useState({ w: window.innerWidth, h: window.innerHeight });
  const [open, setOpen] = useState(-1);
  const [step, setStep] = useState<Step>("idle");
  const [asking, setAsking] = useState(false);          // "No" chosen: the helper asks why
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState(false);
  const [done, setDone] = useState<Record<string, string>>({});
  const [toast, setToast] = useState("");
  const [leaving, setLeaving] = useState(false);
  const [ready, setReady] = useState(false);            // the 3D scene exists
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<Scene | null>(null);
  const lastIdx = useRef(-1);
  const sceneKey = useRef("");
  const still = useMemo(stillMode, []);
  useEffect(() => { if (new URLSearchParams(location.search).has("film")) document.body.classList.add("tm-film"); }, []);

  // which businesses exist (one server may hold two)
  useEffect(() => {
    void loadBusinesses().then((l) => {
      setBizList(l);
      setBiz((b) => (b !== null ? b : !l ? "" : l.length === 1 ? l[0].id : null));
    });
  }, []);
  const choosing = biz === null && !!bizList && bizList.length > 1;

  // the team of the chosen business
  useEffect(() => {
    if (biz === null) return;
    let dead = false;
    setTeam(null); setErr(false); setDone({}); setToast(""); setLeaving(false);
    loadTeam(biz).then((t) => {
      if (dead) return;
      setTeam(t);
      // the payment line needs the evidence from a second request; it fills in after the words are already up
      const pay = t.helpers.find((h) => h.id === "payout_reconciler");
      if (pay?.decisionId) void paymentsFinding(pay, pay.decisionId).then(() => !dead && setTeam({ ...t, helpers: [...t.helpers] }));
    }).catch(() => !dead && setErr(true));
    return () => { dead = true; };
  }, [biz]);
  useEffect(() => {
    const f = () => setVp({ w: window.innerWidth, h: window.innerHeight });
    let t = 0; const d = () => { clearTimeout(t); t = window.setTimeout(f, 120); };
    addEventListener("resize", d); return () => removeEventListener("resize", d);
  }, []);

  const n = team?.helpers.length ?? 0;
  const C = useMemo(() => chooseLayout(vp.w, vp.h), [vp]);
  const L: Layout = useMemo(() => (choosing ? C.layout : layout(vp.w, vp.h, Math.max(n, 1))), [vp, n, choosing, C]);
  const hs = team?.helpers ?? [];

  // 3D arrives after the words are on screen
  useEffect(() => {
    if (!canvas.current || (!team && !choosing)) return;
    let dead = false;
    void import("./scene").then(({ Scene }) => {
      if (dead || !canvas.current || scene.current) return;
      const s = new Scene(canvas.current, still);
      scene.current = s; s.start(); (window as any).__team = { scene: s }; setReady(true);
    });
    return () => { dead = true; };
  }, [team, choosing, still]);
  useEffect(() => () => { scene.current?.dispose(); scene.current = null; }, []);
  useEffect(() => {
    const s = scene.current; if (!s || !ready || (!team && !choosing)) return;
    const key = `${choosing ? "choose" : biz}`;
    if (choosing) s.build(L, [], []); else s.build(L, hs.map((h) => h.color), hs.map((h) => h.id));
    if (choosing) s.addTips(C.tips);
    if (sceneKey.current !== key) { s.resetGrow(); sceneKey.current = key; }
    s.setScroll(window.scrollY); s.grow(1); s.focus(open);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, team, choosing, L]);
  useEffect(() => {
    const f = () => scene.current?.setScroll(window.scrollY);
    addEventListener("scroll", f, { passive: true }); return () => removeEventListener("scroll", f);
  }, []);

  // open / close and the browser's back button share one rule: history decides
  const applyOpen = useCallback((i: number) => {
    setOpen(i); setStep("idle"); setAsking(false); setFailed(false); setNote("");
    scene.current?.focus(i);
    document.body.classList.toggle("tm-lock", i >= 0);
    if (i < 0) setTimeout(() => document.querySelector<HTMLElement>(`[data-label="${lastIdx.current}"]`)?.focus({ preventScroll: true }), 30);
  }, []);
  const openAt = useCallback((i: number) => {
    lastIdx.current = i; setToast("");
    history.pushState({ open: i }, "", location.href);
    applyOpen(i);
  }, [applyOpen]);
  const closeNow = useCallback(() => { if (history.state?.open >= 0) history.back(); else applyOpen(-1); }, [applyOpen]);
  useEffect(() => {
    const pop = () => {
      const b = new URLSearchParams(location.search).get("b");
      setBiz((cur) => (b ?? (bizList === null ? "" : null)) === cur ? cur : (b ?? (bizList === null ? "" : null)));
      applyOpen(typeof history.state?.open === "number" ? history.state.open : -1);
    };
    addEventListener("popstate", pop); return () => removeEventListener("popstate", pop);
  }, [applyOpen, bizList]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape" && open >= 0) closeNow(); };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, [open, closeNow]);
  useLayoutEffect(() => { if (open >= 0) (document.querySelector<HTMLElement>(".tm-yes") ?? document.querySelector<HTMLElement>(".tm-back"))?.focus({ preventScroll: true }); }, [open]);

  // choosing and switching
  const go = useCallback((id: string) => {
    const u = new URL(location.href); u.searchParams.set("b", id);
    history.pushState({}, "", u.toString()); setBiz(id);
  }, []);
  const pick = (i: number) => { scene.current?.hotTip(i); go(bizList![i].id); };
  const other = bizList && biz ? bizList.find((b) => b.id !== biz) : undefined;
  const switchTo = (b: Biz) => {
    setLeaving(true); scene.current?.grow(0);       // the branches draw back into the cell
    window.setTimeout(() => go(b.id), still ? 0 : 1100);
  };

  const next = hs.findIndex((h) => h.pending && !done[h.id]);
  const waiting = hs.filter((h) => h.pending && !done[h.id]).length;

  const answer = async (h: Helper, i: number, yes: boolean, reason?: string) => {
    setStep("busy");
    try {
      await decide(h, yes, reason);
    } catch { setFailed(true); setStep("idle"); return; }
    setFailed(false);
    const text = yes ? (h.doneText ?? "Done.") : `Held. Nothing was sent, and your reason is kept with it.`;
    const land = () => { setDone((d) => ({ ...d, [h.id]: yes ? "You said yes. Done." : "You said no. Held." })); setToast(yes ? text + " Pretend: nothing leaves the demo." : text); };
    if (!yes) { setStep("fold"); window.setTimeout(() => { closeNow(); land(); }, still ? 0 : 450); return; }
    setStep("stamp"); scene.current?.stamp(i);
    window.setTimeout(() => {
      setStep("fold");
      window.setTimeout(() => {
        closeNow();
        if (scene.current) {
          if (L.mode === "phone") window.scrollTo({ top: 0, behavior: still ? "auto" : "smooth" });
          window.setTimeout(() => scene.current?.sendNote(i, land), still ? 0 : 450);
        } else land();
      }, still ? 0 : 420);
    }, still ? 0 : 650);
  };
  const askWhy = (i: number) => { setStep("fold"); setAsking(true); scene.current?.listen(i); };

  const cur = open >= 0 ? hs[open] : undefined;
  const f = L.focus;
  const title = choosing ? "Two businesses. Pick one." : team ? `${team.company.replace(/ & /g, "\u00A0&\u00A0").replace(/ (\S+)$/, "\u00A0$1")}\u00A0team` : "\u00A0";

  return (
    <main className={`tm ${L.mode} ${open >= 0 ? "is-open" : ""} ${leaving ? "is-leaving" : ""} ${choosing ? "is-choosing" : ""}`} style={{ height: L.mode === "phone" ? L.pageH : "100vh" }}>
      <canvas ref={canvas} className="tm-canvas" aria-hidden="true" />
      <header className="tm-head" style={{ left: L.head.x, top: L.head.y, width: L.head.w }}>
        <h1>{title}</h1>
        {choosing && <p role="status">Each has its own team of helpers. The data is made up.</p>}
        {team && !choosing && <p role="status">{toast || (waiting > 0 ? `One team. ${waiting} ${waiting === 1 ? "thing waits" : "things wait"} for your yes.` : "One team. All answered for now.")}</p>}
        {team && !choosing && next >= 0 && <button className="tm-cta" onClick={() => openAt(next)}>Open {hs[next].name}</button>}
        {err && <p className="tm-err">The team did not load. Reload to try again.</p>}
      </header>

      {choosing && bizList!.map((b, i) => (
        <button key={b.id} className="tm-lab tm-pick" data-label={i} style={{ left: C.labels[i].x, top: C.labels[i].y, width: C.labels[i].w, textAlign: C.labels[i].align }} onClick={() => pick(i)}>
          <b className="tm-name" style={{ ["--c" as string]: i ? "#4F8A5B" : "#D9290F" }}>{b.short}</b>
          <span className="tm-line">{firstSentence(b.line)}</span>
        </button>
      ))}

      {!choosing && open < 0 && hs.map((h, i) => {
        const s = L.slots[i]; if (!s) return null;
        return (
          <div key={h.id} className="tm-slot">
            <button className="tm-hit" tabIndex={-1} aria-hidden="true" data-puppet={i}
              style={{ left: s.bar.x - 0.55 * L.S, top: s.bar.y - 0.1 * L.S, width: 1.1 * L.S, height: 1.73 * L.S }}
              onClick={() => openAt(i)} />
            <button className={`tm-lab ${done[h.id] ? "is-done" : ""}`} data-label={i}
              style={{ left: s.label.x, top: s.label.y, width: s.label.w, textAlign: s.label.align }}
              onClick={() => openAt(i)}>
              <b className="tm-name" style={{ ["--c" as string]: h.color }}>{h.name}</b>
              <span className="tm-line">{done[h.id] ?? h.line}</span>
            </button>
          </div>
        );
      })}

      {cur && (
        <>
          <div className="tm-fname" style={{ left: f.name.x, top: f.name.y, width: f.name.w, textAlign: f.name.align }}>
            <b className="tm-name" style={{ ["--c" as string]: cur.color }}>{cur.name}</b>
          </div>
          <button className="tm-back" onClick={closeNow}>‹ Back</button>
          <section className={`tm-strip ${f.strip.origin} ${step === "idle" || step === "busy" ? "" : step}`} aria-label={`${cur.name}: details`}
            style={{ left: f.strip.x, top: f.strip.y, width: f.strip.w, maxHeight: f.strip.h }}>
            <div className="tm-paper">
              <div className="tm-body">
                <h2 className="tm-big">{cur.head ?? cur.line}</h2>
                {(cur.why ?? cur.found) && <p className="tm-why">{cur.why ?? cur.found}</p>}
                {cur.suggests && cur.pending && !done[cur.id] && <p className="tm-act"><b>Wants to:</b> {cur.suggests}</p>}
              </div>
              {cur.pending && !done[cur.id] ? (
                <footer className="tm-foot">
                  <button className="tm-yes" disabled={step !== "idle"} onClick={() => answer(cur, open, true)}>{step === "busy" ? "Sending…" : "Yes, do it"}</button>
                  <button className="tm-no" disabled={step !== "idle"} onClick={() => askWhy(open)}>No</button>
                  {failed && <span className="tm-fail" role="alert">That did not go through. Try again.</span>}
                </footer>
              ) : <p className="tm-calm">{done[cur.id] ? done[cur.id] : "Nothing waits for you here."}</p>}
              <div className="tm-small">
                {cur.came && <p><b>What came in.</b> {cur.came}</p>}
                {cur.found && !dup(cur) && <p><b>What it found.</b> {cur.found}</p>}
                {cur.mayNot.length > 0 && <p><b>It may not.</b> {cur.mayNot.join(" ")}</p>}
              </div>
              <div className="tm-stamp" aria-hidden="true">Yes</div>
            </div>
          </section>
          {asking && (
            <section className={`tm-strip ${f.strip.origin}`} aria-label="Why not?" style={{ left: f.strip.x, top: f.strip.y, width: f.strip.w }}>
              <div className="tm-paper tm-whypaper">
                <h2 className="tm-big">Why not?</h2>
                <p className="tm-why">Nothing is sent. A short reason helps {cur.name} next time.</p>
                <div className="tm-chips">
                  {reasonsFor(cur.id).map((r) => <button key={r} className="tm-chip" onClick={() => answer(cur, open, false, note.trim() ? `${r}: ${note.trim()}` : r)}>{r}</button>)}
                </div>
                <label className="tm-noteline"><span>One line, if you like</span>
                  <input value={note} maxLength={140} onChange={(e) => setNote(e.target.value)} />
                </label>
                <button className="tm-no" onClick={() => answer(cur, open, false, note.trim() || "Not now")}>Skip</button>
                {failed && <span className="tm-fail" role="alert">That did not go through. Try again.</span>}
              </div>
            </section>
          )}
        </>
      )}

      <p className="tm-foot-note"><span>Example company, made-up data.</span>
        {other && open < 0 && <button className="tm-switch" onClick={() => switchTo(other)}>Switch to {other.short}</button>}
      </p>
    </main>
  );
}
