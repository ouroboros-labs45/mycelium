import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import "./team.css";
import { decide, loadTeam, paymentsFinding, type Helper, type Team as TeamData } from "./data";
import { layout, type Layout } from "./layout";
import type { Scene } from "./scene";

const stillMode = () =>
  new URLSearchParams(location.search).has("still") || matchMedia("(prefers-reduced-motion: reduce)").matches || (navigator.hardwareConcurrency ?? 4) <= 2;

type Step = "idle" | "stamp" | "fold";

export function Team() {
  const [team, setTeam] = useState<TeamData | null>(null);
  const [err, setErr] = useState(false);
  const [vp, setVp] = useState({ w: window.innerWidth, h: window.innerHeight });
  const [open, setOpen] = useState(-1);
  const [step, setStep] = useState<Step>("idle");
  const [asking, setAsking] = useState(false);          // "No" chosen: pick a reason
  const [failed, setFailed] = useState(false);
  const [done, setDone] = useState<Record<string, string>>({});
  const [toast, setToast] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<Scene | null>(null);
  const lastIdx = useRef(-1);
  const still = useMemo(stillMode, []);

  useEffect(() => {
    loadTeam().then((t) => {
      setTeam(t);
      // the payment line needs the evidence from a second request; it fills in after the words are already up
      const pay = t.helpers.find((h) => h.id === "payout_reconciler");
      if (pay?.decisionId) void paymentsFinding(pay, pay.decisionId).then(() => setTeam({ ...t, helpers: [...t.helpers] }));
    }).catch(() => setErr(true));
  }, []);
  useEffect(() => {
    const f = () => setVp({ w: window.innerWidth, h: window.innerHeight });
    let t = 0; const d = () => { clearTimeout(t); t = window.setTimeout(f, 120); };
    addEventListener("resize", d); return () => removeEventListener("resize", d);
  }, []);

  const n = team?.helpers.length ?? 0;
  const L: Layout = useMemo(() => layout(vp.w, vp.h, Math.max(n, 1)), [vp, n]);
  const hs = team?.helpers ?? [];

  // 3D arrives after the words are on screen
  useEffect(() => {
    if (!team || !canvas.current) return;
    let dead = false;
    void import("./scene").then(({ Scene }) => {
      if (dead || !canvas.current) return;
      const s = new Scene(canvas.current, still);
      scene.current = s;
      s.build(L, team.helpers.map((h) => h.color), team.helpers.map((h) => h.id));
      s.setScroll(window.scrollY); s.grow(1); s.start();
      (window as any).__team = { scene: s };
    });
    return () => { dead = true; scene.current?.dispose(); scene.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [team, still]);
  useEffect(() => { scene.current?.build(L, hs.map((h) => h.color), hs.map((h) => h.id)); scene.current?.setScroll(window.scrollY); scene.current?.focus(open); }, [L]); // eslint-disable-line
  useEffect(() => {
    const f = () => scene.current?.setScroll(window.scrollY);
    addEventListener("scroll", f, { passive: true }); return () => removeEventListener("scroll", f);
  }, []);

  const close = useCallback(() => {
    setOpen(-1); setStep("idle"); setAsking(false); setFailed(false); scene.current?.focus(-1);
    document.body.classList.remove("tm-lock");
    setTimeout(() => document.querySelector<HTMLElement>(`[data-label="${lastIdx.current}"]`)?.focus({ preventScroll: true }), 30);
  }, []);
  const openAt = useCallback((i: number) => {
    lastIdx.current = i; setOpen(i); setStep("idle"); setAsking(false); setFailed(false); setToast("");
    document.body.classList.add("tm-lock"); scene.current?.focus(i);
  }, []);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape" && open >= 0) close(); };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, [open, close]);
  useLayoutEffect(() => { if (open >= 0) (document.querySelector<HTMLElement>(".tm-yes") ?? document.querySelector<HTMLElement>(".tm-back"))?.focus({ preventScroll: true }); }, [open]);

  const next = hs.findIndex((h) => h.pending && !done[h.id]);
  const waiting = hs.filter((h) => h.pending && !done[h.id]).length;

  const answer = async (h: Helper, i: number, yes: boolean, reason?: string) => {
    try {
      await decide(h, yes, reason);
    } catch { setFailed(true); return; }
    setFailed(false); setStep(yes ? "stamp" : "fold"); if (yes) scene.current?.stamp(i);
    const finish = () => {
      setStep("fold");
      window.setTimeout(() => {
        setOpen(-1); setStep("idle"); setAsking(false); document.body.classList.remove("tm-lock");
        scene.current?.focus(-1);
        const text = yes ? (h.doneText ?? "Done.") : "Held. Nothing was sent.";
        const land = () => { setDone((d) => ({ ...d, [h.id]: yes ? "You said yes. Done." : "You said no. Held." })); setToast(yes ? text + " Pretend: nothing leaves the demo." : text); };
        if (yes && scene.current) {
          if (L.mode === "phone") window.scrollTo({ top: 0, behavior: still ? "auto" : "smooth" });
          window.setTimeout(() => scene.current?.sendNote(i, land), still ? 0 : 450);
        } else land();
      }, still ? 0 : 420);
    };
    window.setTimeout(finish, yes && !still ? 650 : 0);
  };

  const cur = open >= 0 ? hs[open] : undefined;
  const f = L.focus;

  return (
    <main className={`tm ${L.mode} ${open >= 0 ? "is-open" : ""}`} style={{ height: L.mode === "phone" ? L.pageH : "100vh" }}>
      <canvas ref={canvas} className="tm-canvas" aria-hidden="true" />
      <header className="tm-head" style={{ left: L.head.x, top: L.head.y, width: L.head.w }}>
        <h1>{team ? `${team.company.replace(/ /g, "\u00A0")}'s team` : "\u00A0"}</h1>
        {team && <p role="status">{toast || (waiting > 0 ? `One team. ${waiting} ${waiting === 1 ? "thing waits" : "things wait"} for your yes.` : "One team. All answered for now.")}</p>}
        {team && next >= 0 && (
          <button className="tm-cta" onClick={() => openAt(next)}>{Object.keys(done).length ? `Open ${hs[next].name}` : `Open ${hs[next].name}`}</button>
        )}
        {err && <p className="tm-err">The team did not load. Reload to try again.</p>}
      </header>

      {open < 0 && hs.map((h, i) => {
        const s = L.slots[i];
        return (
          <div key={h.id}>
            <button className="tm-hit" tabIndex={-1} aria-hidden="true" data-puppet={i}
              style={{ left: s.bar.x - 0.46 * L.S, top: s.bar.y - 0.1 * L.S, width: 0.92 * L.S, height: 1.73 * L.S }}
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
          <button className="tm-back" onClick={close}>‹ Back</button>
          <section className={`tm-strip ${f.strip.origin} ${step}`} aria-label={`${cur.name}: details`}
            style={{ left: f.strip.x, top: f.strip.y, width: f.strip.w, maxHeight: f.strip.h, ...(L.mode === "wide" ? { height: f.strip.h } : {}) }}>
            <div className="tm-paper">
              <div className="tm-body">
                {cur.came && <div><h3>What came in</h3><p>{cur.came}</p></div>}
                {cur.found && <div><h3>What it found</h3><p>{cur.found}</p></div>}
                {cur.suggests && <div><h3>What it suggests</h3><p>{cur.suggests}</p></div>}
                {cur.mayNot.length > 0 && <div><h3>What it may not do</h3><p>{cur.mayNot.join(" ")}</p></div>}
              </div>
              {cur.pending && !done[cur.id] && (
                <footer className="tm-foot">
                  {!asking ? (
                    <>
                      <button className="tm-yes" disabled={step !== "idle"} onClick={() => answer(cur, open, true)}>Yes, do it</button>
                      <button className="tm-no" disabled={step !== "idle"} onClick={() => setAsking(true)}>No</button>
                    </>
                  ) : (
                    <>
                      <span className="tm-ask">Why not?</span>
                      {["Not now", "Too high", "I'll check first"].map((r) => (
                        <button key={r} className="tm-chip" onClick={() => answer(cur, open, false, r)}>{r}</button>
                      ))}
                    </>
                  )}
                  {failed && <span className="tm-fail" role="alert">That did not go through. Try again.</span>}
                </footer>
              )}
              <div className="tm-stamp" aria-hidden="true">Yes</div>
            </div>
          </section>
        </>
      )}

      <p className="tm-foot-note">Example company, made-up data.</p>
    </main>
  );
}
