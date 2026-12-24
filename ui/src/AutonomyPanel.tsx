import { helperName, plainText } from "./plain";
import type { Cell, DialName, HumanTouchLine, OrgData } from "./types";
import { capName } from "./capNames";
import { Card, Dial, Empty, Skeleton } from "./ui";

type RawLine = HumanTouchLine & { capabilities?: string[]; tags?: string[] };

/** Find a human-touch line that forbids or marks human-only autonomy for a capability. */
export function findLockLine(cap: string, lines: HumanTouchLine[]): HumanTouchLine | undefined {
  for (const raw of lines as RawLine[]) {
    if (raw.rule !== "forbid" && raw.rule !== "human_only") continue;
    if (raw.capabilities?.some((prefix) => cap.startsWith(prefix))) {
      // For udhaar_regular_clients (forbid on udhaar.), lock send_reminder / hold_credit, not summary
      if (raw.id === "udhaar_regular_clients" && cap === "udhaar.summary") continue;
      return raw;
    }
    if (raw.tags?.some((tag) => {
      if (tag === "pricing" && cap.startsWith("pricing.")) return true;
      if (tag === "tax_filing" && (cap.includes("vat") || cap.includes("tax"))) return true;
      return false;
    })) {
      return raw;
    }
  }
  return undefined;
}

function lockHint(line: HumanTouchLine): string {
  if (line.id === "udhaar_regular_clients") return "for family";
  if (line.id === "price_change") return "for pricing";
  if (line.id === "uae_tax_filing") return "for VAT filing";
  return "";
}

export function AutonomyPanel({
  org,
  error,
  pendingCount,
  onDial,
  onReviewWaiting,
  onHistory,
}: {
  org?: OrgData;
  error: string | null;
  pendingCount: number;
  onDial: (cell: Cell, cap: string, level: DialName) => void;
  onReviewWaiting: () => void;
  onHistory: () => void;
}) {
  const lines = org?.human_touch_lines ?? [];
  const rows: { cell: Cell; cap: string; level: number; lock?: HumanTouchLine }[] = [];
  for (const cell of org?.cells ?? []) {
    if (cell.status !== "active") continue;
    for (const [cap, level] of Object.entries(cell.autonomy)) {
      if (cap === "org.route") continue;
      rows.push({ cell, cap, level, lock: findLockLine(cap, lines) });
    }
  }

  const forbidOrHumanLines = lines.filter((l) => l.rule === "forbid" || l.rule === "human_only");

  return (
    <Card
      title={<span title="autonomy dials">How much it may do alone</span>}
      sub={<span title="two rejections drop a step">Two rejections with reasons in 7 days lower it one step</span>}
      flush
      foot={
        <>
          <button
            type="button"
            className="btn btn-primary"
            disabled={pendingCount === 0}
            onClick={onReviewWaiting}
          >
            {pendingCount > 0 ? `Review ${pendingCount} waiting for you` : "Nothing waiting for you"}
          </button>
          <button type="button" className="btn btn-ghost" onClick={onHistory}>
            All decisions
          </button>
        </>
      }
    >
      {!org ? (
        error ? <Empty>Can't load these settings: {error}</Empty> : <Skeleton lines={4} />
      ) : rows.length === 0 ? (
        <Empty>No jobs set up yet.</Empty>
      ) : (
        <>
          <ul className="auto-list">
            {rows.map(({ cell, cap, level, lock }) => {
              const hint = lock ? lockHint(lock) : "";
              return (
                <li key={`${cell.id}:${cap}`} className="auto-row">
                  <div className="auto-info">
                    <span className="auto-cap" title={cap}>{capName(cap)}</span>
                    <span className="auto-meta">
                      <span title={cell.name}>{helperName(cell.name)}</span>
                      {lock && (
                        <>
                          {" · "}
                          <span className="t-redline" title="human only">only you</span>
                          {hint ? ` ${hint}` : ""}
                        </>
                      )}
                    </span>
                  </div>
                  <Dial
                    level={level}
                    locked={Boolean(lock)}
                    lockReason={lock?.description}
                    onPick={(l) => onDial(cell, cap, l)}
                  />
                </li>
              );
            })}
          </ul>
          {lines.length > 0 && (
            <div className="auto-note">
              <p>
                The team drafts these. The rules about what needs your yes are fixed, and the team can't switch them off.{" "}
                {(forbidOrHumanLines.length > 0 ? forbidOrHumanLines : lines).slice(0, 2).map((l, idx) => (
                  <span key={l.id}>
                    {idx > 0 && " "}
                    <span className={l.rule === "forbid" || l.rule === "human_only" ? "t-redline" : ""}>
                      {plainText(l.description)}
                    </span>
                  </span>
                ))}
              </p>
            </div>
          )}
        </>
      )}
    </Card>
  );
}
