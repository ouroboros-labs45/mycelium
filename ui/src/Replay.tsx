import { useEffect, useMemo, useRef } from "react";
import type { BusEvent } from "./types";
import { fmtClock } from "./format";
import { isEvoEvent, isKey, sentence } from "./replay";
import { Chip, Dot } from "./ui";

export interface StoryStep { id: string; title: string; ok: boolean; detail?: string; skipped?: boolean }
export type StoryState =
  | { phase: "running" }
  | { phase: "done"; steps: StoryStep[]; shown: number }
  | { phase: "error"; message: string };

function idxOf(events: BusEvent[], seq: number): number {
  let lo = 0, hi = events.length - 1, ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (events[mid].seq <= seq) { ans = mid; lo = mid + 1; } else hi = mid - 1;
  }
  return ans;
}

function PlayIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
      <path d="M4.5 3.2L12.5 8L4.5 12.8V3.2Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  );
}

function PauseIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
      <path d="M5 3.5V12.5M11 3.5V12.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

export function ReplayBar({
  events,
  seq,
  setSeq,
  playing,
  setPlaying,
  speed,
  setSpeed,
  name,
  open = false,
  onClose,
}: {
  events: BusEvent[];
  seq: number | null;
  setSeq: (s: number | null) => void;
  playing: boolean;
  setPlaying: (p: boolean) => void;
  speed: 1 | 4;
  setSpeed: (s: 1 | 4) => void;
  name: (id: string | null) => string;
  open?: boolean;
  onClose?: () => void;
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
    if (live || idx >= n - 1) setSeq(events[0].seq);
    setPlaying(true);
  };
  const jump = () => {
    if (nextKey === undefined) return;
    setSeq(events[nextKey].seq);
  };
  const pct = (i: number) => (n > 1 ? (i / (n - 1)) * 100 : 0);
  const tickTone = (e: BusEvent) => (isEvoEvent(e) ? "memory" : e.type.startsWith("council") ? "wait" : "accent");

  return (
    <section className={`replay ${live && !open ? "is-live" : "is-open"}`} aria-label="Timeline replay">
      <div className="replay-in">
        <div className="replay-row">
          <button
            type="button"
            className="btn btn-ghost btn-sm replay-play"
            onClick={togglePlay}
            disabled={n === 0}
            aria-label={playing ? "Pause" : "Play"}
          >
            {playing ? <PauseIcon /> : <PlayIcon />}
            <span>{playing ? "Pause" : "Play"}</span>
          </button>

          <div className="seg" role="radiogroup" aria-label="Playback speed">
            {([1, 4] as const).map((s) => (
              <button
                key={s}
                type="button"
                role="radio"
                aria-checked={speed === s}
                className={`seg-opt ${speed === s ? "on" : ""}`}
                onClick={() => setSpeed(s)}
                title="Playback speed (1× = 4 events/s)"
              >
                {s}×
              </button>
            ))}
          </div>

          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={jump}
            disabled={nextKey === undefined}
            title="Next split, team review or change in what a helper may do"
          >
            Next key moment →
          </button>

          <span className="replay-spacer" />

          {!live && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => { setPlaying(false); setSeq(null); }}
            >
              Back to live
            </button>
          )}
          <span className="replay-pos">{n === 0 ? "no events" : `${idx + 1} / ${n}`}</span>
          {live && onClose && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>Close</button>
          )}
        </div>

        <div className="replay-track">
          <input
            type="range"
            min={0}
            max={Math.max(0, n - 1)}
            step={1}
            value={Math.max(0, idx)}
            disabled={n === 0}
            aria-label="Scrub the event log"
            onChange={(e) => { const i = Number(e.target.value); setPlaying(false); setSeq(events[i]?.seq ?? null); }}
          />
          <div className="replay-ticks" aria-hidden>
            {keys.map((i) => <i key={i} className={`tick tick-${tickTone(events[i])}`} style={{ left: `${pct(i)}%` }} />)}
          </div>
        </div>

        <div className="replay-now" aria-live="polite">
          {cur ? (
            <>
              <span className="mono-sm dim">#{cur.seq} · {fmtClock(cur.wall_time)}</span>
              <Chip tone={isKey(cur) ? "violet" : "neutral"}>{cur.type}</Chip>
              <span className="replay-sentence">{sentence(cur, name)}</span>
            </>
          ) : (
            <span className="sub">No events yet. Hit Run the story.</span>
          )}
        </div>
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
        <h3 className="modal-title">
          {state.phase === "error" ? "Couldn't run the story" : finished ? "Story ready · starting replay" : "Running the story…"}
        </h3>
        {state.phase === "running" && (
          <ul className="steps">
            <li className="step run">
              <i className="dot dot-wait pulse-dot" aria-hidden />
              <span>Building an example shop's week…</span>
            </li>
          </ul>
        )}
        {state.phase === "done" && (
          <ul className="steps">
            {state.steps.map((s, i) => i < state.shown ? (
              <li key={s.id} className={`step ${s.ok ? "ok" : "bad"}`}>
                <Dot tone={s.ok ? "accent" : "redline"} />
                <div>
                  <b>{s.title}</b>
                  {s.skipped && <span className="dim"> · already done</span>}
                  {s.detail && <div className="sub">{s.detail}</div>}
                </div>
              </li>
            ) : i === state.shown ? (
              <li key={s.id} className="step run">
                <i className="dot dot-wait pulse-dot" aria-hidden />
                <span>{s.title}</span>
              </li>
            ) : null)}
          </ul>
        )}
        {state.phase === "error" && <p className="sub">{state.message}</p>}
        <div className="modal-actions">
          {state.phase !== "running" && (
            <button type="button" className="btn" onClick={onClose}>
              {state.phase === "error" ? "Close" : "Skip to replay"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
