import { plainText, placeName } from "./plain";
import { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import type { OrgData, RouterPrediction, RouterSideBySide } from "./types";
import { fmtNum, fmtPct } from "./format";
import { Card, Chip, Dot, Empty, Skeleton } from "./ui";

const MODE: Record<string, { label: string; tone: string }> = {
  llm_only: { label: "Baseline only", tone: "neutral" },
  shadow: { label: "Practice mode (not acting yet)", tone: "amber" },
  world_primary: { label: "World primary", tone: "green" },
};
const SRC: Record<string, string> = { llm: "Simple rule", world: "Forecast check" };

function Side({ title, p, picked }: { title: string; p: RouterPrediction; picked: boolean }) {
  const o = p.outcomes;
  const p50 = o.portions_p50;
  return (
    <div className={`rt-side ${picked ? "picked" : ""}`}>
      <div className="rt-h">
        {picked && <Dot tone="accent" />}
        <span>{title}</span>
        {picked && <span className="sub">· acting</span>}
      </div>
      <div className="rt-p50">
        <span className="big">{p50 != null ? fmtNum(Math.round(p50)) : "—"}</span>{" "}
        <span className="sub">portions (p50)</span>
      </div>
      {o.portions_p10 != null && o.portions_p90 != null
        ? <div className="sub">p10–p90: {fmtNum(Math.round(o.portions_p10))} – {fmtNum(Math.round(o.portions_p90))}</div>
        : <div className="sub">point estimate, no interval</div>}
      <div className="sub">confidence {fmtPct(p.confidence)}</div>
      <div className="rt-drivers">
        {p.drivers_used.length === 0
          ? <span className="faint">no drivers used</span>
          : p.drivers_used.map((d) => <span key={d}>{d}</span>)}
      </div>
      <details className="rt-assume">
        <summary>{p.assumptions.length} assumptions</summary>
        <ul>{p.assumptions.map((a, i) => <li key={i}>{plainText(a)}</li>)}</ul>
      </details>
    </div>
  );
}

function WinBar({ row, params }: { row: NonNullable<RouterSideBySide["scoreboard_row"]>; params: RouterSideBySide["params"] }) {
  const w = row.world_win_rate;
  const pos = (v: number) => `${Math.min(100, Math.max(0, v * 100))}%`;
  const promoted = w != null && w >= params.promote_min_win_rate;
  return (
    <div className="winbar" title="Share of scored days where World's error beat the baseline's">
      <div className="winbar-h">
        <span>World win rate vs baseline</span>
        <b>{w == null ? "—" : fmtPct(w)}</b>
        <span className="sub">· {row.sample_count} days scored</span>
      </div>
      <div className="winbar-track">
        {w != null && <div className={`winbar-fill ${promoted ? "is-accent" : ""}`} style={{ width: pos(w) }} />}
        <i className="mark demote" style={{ left: pos(params.demote_win_rate) }} />
        <i className="mark promote" style={{ left: pos(params.promote_min_win_rate) }} />
      </div>
      <div className="winbar-legend">
        <span style={{ left: pos(params.demote_win_rate) }} className="lg demote">demote &lt; {fmtPct(params.demote_win_rate)}</span>
        <span style={{ left: pos(params.promote_min_win_rate) }} className="lg promote">promote ≥ {fmtPct(params.promote_min_win_rate)}</span>
      </div>
      <div className="sub">
        MAE: baseline {row.llm_mae != null ? fmtNum(Math.round(row.llm_mae * 10) / 10) : "—"} · World{" "}
        {row.world_mae != null ? fmtNum(Math.round(row.world_mae * 10) / 10) : "—"} (lower is better). Promotion also needs ≥{" "}
        {params.promote_min_samples} samples.
      </div>
    </div>
  );
}

export function RouterCard({ org, day: dayProp }: { org?: OrgData; day?: string }) {
  const outlets = useMemo(
    () => (org?.partitions ?? []).filter((p) => p.kind === "branch" && p.id.startsWith("branch:hyd-")).map((p) => p.id.slice("branch:".length)),
    [org],
  );
  const [outlet, setOutlet] = useState("");
  const [day, setDay] = useState(() => dayProp || new Date().toISOString().slice(0, 10));
  const used = outlet || outlets[0] || "";
  const [res, setRes] = useState<RouterSideBySide | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!used || !day) return;
    let stale = false;
    setBusy(true);
    api.router(used, day)
      .then((r) => { if (!stale) { setRes(r); setErr(null); } })
      .catch((e) => { if (!stale) setErr(e instanceof Error ? e.message : String(e)); })
      .finally(() => { if (!stale) setBusy(false); });
    return () => { stale = true; };
  }, [used, day]);

  const mode = res ? MODE[res.route.mode] ?? { label: res.route.mode, tone: "neutral" } : null;
  return (
    <Card
      title="Router"
      sub="baseline vs World"
      className="router"
      right={
        <div className="rt-pickers">
          <select value={used} onChange={(e) => setOutlet(e.target.value)} disabled={outlets.length === 0} aria-label="Outlet">
            {outlets.length === 0 && <option value="">loading…</option>}
            {outlets.map((id) => <option key={id} value={id}>{placeName(id)}</option>)}
          </select>
          <input type="date" title="Day this comparison is for" value={day} onChange={(e) => setDay(e.target.value)} aria-label="Day" />
        </div>
      }
      foot={res?.note ? <span>{plainText(res.note)}</span> : undefined}
    >
      <p className="sub whatif-lead">
        Same prep question, two forecasters. The router lets World act only after it has beaten the baseline (a stub standing in for an LLM) on scored days.
      </p>
      {err ? <Empty>Can't load the router comparison: {err}</Empty> : !res ? <Skeleton lines={4} /> : (
        <div className={busy ? "rt-busy" : ""}>
          <div className="rt-grid">
            <Side title={SRC.llm} p={res.llm} picked={res.route.selected === "llm"} />
            <div className="rt-mid">
              <Chip tone={mode!.tone}>Picks {res.route.selected === "world" ? "World" : "Baseline"}</Chip>
              <div className="sub">{mode!.label}{res.route.explored && " · exploring"}</div>
              <div className="sub">{plainText(res.route.rationale)}</div>
            </div>
            <Side title={SRC.world} p={res.world} picked={res.route.selected === "world"} />
          </div>
          {res.scoreboard_row ? (
            <WinBar row={res.scoreboard_row} params={res.params} />
          ) : (
            <p className="sub" style={{ marginTop: 12 }}>No scoreboard yet for this decision type: run a forecast check first.</p>
          )}
        </div>
      )}
    </Card>
  );
}
