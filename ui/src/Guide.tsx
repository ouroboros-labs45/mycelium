// First-visit guide for the inside view: three short steps, skippable, never shown again once closed.
import { useEffect, useRef, useState } from "react";

const KEY = "mycelium.guide.v1";
const STEPS = [
  { h: "This is the shop's back office.", p: "Each row is a job a helper did, or a draft waiting for you. The shop and its orders are made up, and nothing is really sent." },
  { h: "Approve or reject one item.", p: "Rows waiting for you have two buttons. Approve sends the draft. Reject stops it, and the helper learns from your reason." },
  { h: "Then see why.", p: "Tap any row. You'll see what the helper checked, which notes it used, and who agreed." },
];

function seen() { try { return localStorage.getItem(KEY) === "1"; } catch { return true; } }

export function Guide({ hidden }: { hidden?: boolean }) {
  const [i, setI] = useState<number | null>(() => (seen() || new URLSearchParams(location.search).has("noguide") ? null : 0));
  const next = useRef<HTMLButtonElement>(null);
  useEffect(() => { if (i !== null) next.current?.focus({ preventScroll: true }); }, [i]);
  if (i === null || hidden) return null;
  const close = () => { try { localStorage.setItem(KEY, "1"); } catch { /* private mode: fine */ } setI(null); };
  const s = STEPS[i], last = i === STEPS.length - 1;
  return (
    <aside className="guide" role="dialog" aria-modal="false" aria-labelledby="guide-h" onKeyDown={(e) => e.key === "Escape" && close()}>
      <p className="guide-n">Step {i + 1} of {STEPS.length}</p>
      <h2 id="guide-h">{s.h}</h2>
      <p>{s.p}</p>
      <div className="guide-act">
        <button ref={next} className="guide-next" onClick={() => (last ? close() : setI(i + 1))}>{last ? "Got it, let me try" : "Next"}</button>
        {!last && <button className="guide-skip" onClick={close}>Skip the guide</button>}
      </div>
    </aside>
  );
}
