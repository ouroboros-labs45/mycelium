import { useEffect, useMemo, useRef } from "react";
import type { BusEvent } from "./types";
import { fmtClock } from "./format";
import { isKey, sentence } from "./replay";
import { Chip } from "./ui";

export interface StoryStep { id: string; title: string; ok: boolean; detail?: string; skipped?: boolean }
export type StoryState =
  | { phase: "running" }
  | { phase: "done"; steps: StoryStep[]; shown: number }
  | { phase: "error"; message: string };

function idxOf(events: BusEvent[], seq: number): number {
  let lo = 0, hi = events.length - 1, ans = -1;
  while (lo <= hi) { const mid = (lo + hi) >> 1; if (events[mid].seq <= seq) { ans = mid; lo = mid + 1; } else hi = mid - 1; }
  return ans;
}

export function ReplayBar({ events, seq, setSeq, playing, setPlaying, speed, setSpeed, name }: {
  events: BusEvent[]; seq: number | null; setSeq: (s: number | null) => void;
  playing: boolean; setPlaying: (p: boolean) => void; speed: 1 | 4; setSpeed: (s: 1 | 4) => void;
  name: (id: string | null) => string;
}) {
  const n = events.length;
  const live = seq === null;
  const idx = live ? n - 1 : Math.max(0, idxOf(events, seq));
  const cur = events[idx];

  const ref = useRef({ events, idx, live });
  ref.current = { events, idx, live };
  useEffect(() => {
    if (!playing) return;
    const t = setInterval(() => {
      const { events: ev, idx: i, live: lv } = ref.current;
      if (lv || i >= ev.length - 1) { setSeq(null); setPlaying(false); return; }
      setSeq(ev[i + 1].seq);
    }, 1000 / (4 * speed));
    return () => clearInterval(t);
  }, [playing, speed, setSeq, setPlaying]);

  const keys = useMemo(() => events.map((e, i) => (isKey(e) ? i : -1)).filter((i) => i >= 0), [events]);
  const nextKey = keys.find((i) => i > idx);

  const togglePlay = () => {
    if (playing) { setPlaying(false); return; }
    if (n === 0) return;
    if (live || idx >= n - 1) setSeq(events[0].seq);  // replay from the beginning
    setPlaying(true);
  };
  const jump = () => {
    if (nextKey === undefined) return;
    setSeq(events[nextKey].seq);
  };
  const pct = (i: number) => (n > 1 ? (i / (n - 1)) * 100 : 0);
  const dot = (e: BusEvent) => (e.type === "cell.split" || e.type === "cell.merged" ? "violet" : e.type.startsWith("council") ? "blue" : "amber");

  return (
    <section className={`replay ${live ? "is-live" : "is-replay"}`} aria-label="Timeline replay">
      <div className="replay-row">
        <button className="btn btn-sm replay-play" onClick={togglePlay} disabled={n === 0} aria-label={playing ? "Pause" : "Play"}>{playing ? "❚❚ Pause" : "▶ Replay"}</button>
        <button className={`btn btn-sm ${speed === 4 ? "btn-primary" : ""}`} onClick={() => setSpeed(speed === 1 ? 4 : 1)} title="Playback speed (1x = 4 events/s)">{speed}x</button>
        <button className="btn btn-sm" onClick={jump} disabled={nextKey === undefined} title="Next split, council or control change">Next key moment ›</button>
        <span className="replay-spacer" />
        {live
          ? <Chip tone="green" title="Following the newest event">● LIVE</Chip>
          : <button className="btn btn-sm" onClick={() => { setPlaying(false); setSeq(null); }}>Back to live</button>}
        <span className="dim mono replay-pos">{n === 0 ? "no events" : `${idx + 1} / ${n}`}</span>
      </div>
      <div className="replay-track">
        <input type="range" min={0} max={Math.max(0, n - 1)} step={1} value={Math.max(0, idx)} disabled={n === 0}
          aria-label="Scrub the event log"
          onChange={(e) => { const i = Number(e.target.value); setPlaying(false); setSeq(events[i]?.seq ?? null); }} />
        <div className="replay-ticks" aria-hidden>
          {keys.map((i) => <i key={i} className={`tick tick-${dot(events[i])}`} style={{ left: `${pct(i)}%` }} />)}
        </div>
      </div>
      <div className="replay-now" aria-live="polite">
        {cur ? (
          <>
            <span className="mono dim">#{cur.seq} · {fmtClock(cur.wall_time)}</span>
            <Chip tone={isKey(cur) ? "violet" : "neutral"}>{cur.type}</Chip>
            <span className="replay-sentence">{sentence(cur, name)}</span>
          </>
        ) : <span className="dim">No events yet. Hit “Run the story”.</span>}
      </div>
    </section>
  );
}

export function StoryModal({ state, onClose }: { state: StoryState; onClose: () => void }) {
  const done = state.phase === "done";
  const finished = done && state.shown >= state.steps.length;
  return (
    <div className="modal-bg" onMouseDown={(e) => { if (e.target === e.currentTarget && state.phase !== "running") onClose(); }}>
      <div className="modal story" role="dialog" aria-modal="true" aria-label="Run the story">
        <h3>{state.phase === "error" ? "Couldn't run the story" : finished ? "Story ready · starting replay" : "Running the story…"}</h3>
        {state.phase === "running" && <ul className="steps"><li className="step run"><span className="spin" /> Building the synthetic company's week…</li></ul>}
        {state.phase === "done" && (
          <ul className="steps">
            {state.steps.map((s, i) => i < state.shown ? (
              <li key={s.id} className={`step ${s.ok ? "ok" : "bad"}`}>
                <span className="mark">{s.ok ? "✓" : "✗"}</span>
                <div><b>{s.title}</b>{s.skipped && <span className="dim"> · already done</span>}{s.detail && <div className="sub">{s.detail}</div>}</div>
              </li>
            ) : i === state.shown ? <li key={s.id} className="step run"><span className="spin" /> {s.title}</li> : null)}
          </ul>
        )}
        {state.phase === "error" && <p className="dim">{state.message}</p>}
        <div className="modal-actions">
          {state.phase !== "running" && <button className="btn" onClick={onClose}>{state.phase === "error" ? "Close" : "Skip to replay"}</button>}
        </div>
      </div>
    </div>
  );
}
