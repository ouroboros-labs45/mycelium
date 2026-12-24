import { placeName } from "./plain";
import { useEffect, useState } from "react";
import { Card, Chip, Empty, ResidencyChip, Tag } from "./ui";

// Memory fission (v0.2, behind MYCELIUM_FISSION=1): a read-only view of the dry-run report.
// Self-contained on purpose: it probes /api/fission/status and renders nothing unless the flag is on.

interface Placement {
  item_id: string;
  kind: string;
  partition_id: string;
  residency: string;
  rule_id: string | null;
  action: string;
  defaulted: boolean;
  a: string;
  b: string;
  redacted_fields: string[];
  note: string;
}
interface Report {
  ok: boolean;
  total_items: number;
  counts: Record<string, number>;
  per_side: Record<string, Record<string, number>>;
  defaulted_private: number;
  redactions: { item_id: string; rule_id: string | null; fields: string[]; side: string }[];
  blocked: unknown[];
  duplicated: string[];
  rehomed: string[];
  errors: string[];
  unused_rules: string[];
  sample: Placement[];
}

async function call<T>(path: string, init?: RequestInit): Promise<T | null> {
  const res = await fetch(path, init);
  if (res.status === 404 || res.status === 422) return null;
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json() as Promise<T>;
}

const where = (s: string) => (s === "present" ? "kept" : s === "redacted" ? "masked copy" : s);

function FissionReport({ rep }: { rep: Report }) {
  const sides = Object.entries(rep.per_side);
  return (
    <>
      <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--color-border-subtle)", display: "flex", flexDirection: "column", gap: 8 }}>
        <p className="sub">
          {rep.total_items} memory items · {rep.ok ? "every item lands on at least one side" : "plan is not clean"} · dry run, nothing written
        </p>
        <div className="chips">
          {Object.entries(rep.counts).map(([a, n]) => (
            <Chip key={a} tone={n ? "violet" : "neutral"}>{a} · {n}</Chip>
          ))}
          {rep.defaulted_private > 0 && (
            <Chip tone="amber" title="no rule matched: kept by the owner side only">
              defaulted private · {rep.defaulted_private}
            </Chip>
          )}
        </div>
      </div>

      <div className="table-wrap">
        <table className="tbl tbl-sm">
          <thead>
            <tr>
              <th>Side</th>
              <th className="num">Kept</th>
              <th className="num">Masked</th>
              <th className="num">Tombstone</th>
              <th className="num">Blocked</th>
            </tr>
          </thead>
          <tbody>
            {sides.map(([k, s]) => (
              <tr key={k}>
                <td className="mono-sm">{k.toUpperCase()}</td>
                <td className="mono-sm num">{s.present}</td>
                <td className="mono-sm num">{s.redacted}</td>
                <td className="mono-sm num">{s.tombstone}</td>
                <td className="mono-sm num">{s.blocked}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div style={{ padding: "10px 16px", borderTop: "1px solid var(--color-border-subtle)", borderBottom: "1px solid var(--color-border-subtle)" }}>
        <p className="sub">
          Redacted: {rep.redactions.length ? [...new Set(rep.redactions.flatMap((r) => r.fields))].join(", ") : "none"}
          {" · "}{rep.duplicated.length} explicit duplicates · {rep.rehomed.length} re-homed to global
        </p>
        {rep.errors.map((e) => <p key={e} className="err">{e}</p>)}
      </div>

      <div className="table-wrap">
        <table className="tbl tbl-sm">
          <thead>
            <tr>
              <th>Item</th>
              <th>Rule</th>
              <th>A</th>
              <th>B</th>
            </tr>
          </thead>
          <tbody>
            {rep.sample.map((p) => (
              <tr key={p.item_id}>
                <td>
                  <span className="cell-name">{p.kind}</span>{" "}
                  <ResidencyChip r={p.residency} />{" "}
                  <span className="mono-sm dim" title={p.partition_id}>{placeName(p.partition_id)}</span>
                </td>
                <td>
                  <span className="mono-sm">{p.action}</span>
                  <span className="sub"> · {p.rule_id ?? "default"}</span>
                  {p.redacted_fields.length > 0 && <span className="sub"> · masks {p.redacted_fields.join(", ")}</span>}
                </td>
                <td className="sec">{where(p.a)}</td>
                <td className="sec">{where(p.b)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** Mount anywhere: renders null unless the API says the fission flag is on. */
export function FissionGate({ hasSplitRecords }: { hasSplitRecords: boolean }) {
  const [on, setOn] = useState(false);
  const [rep, setRep] = useState<Report | null>(null);
  useEffect(() => {
    // Probing a backend without the split routes logs a 404 in the browser, so only probe when evolution records show it exists.
    if (!hasSplitRecords) return;
    let live = true;
    (async () => {
      try {
        if (!(await call<{ enabled: boolean }>("api/fission/status"))?.enabled) return;
        const r = await call<Report>("api/fission/preview", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: "{}",
        });
        if (live) { setRep(r); setOn(true); }
      } catch { /* API down or flag off: show nothing */ }
    })();
    return () => { live = false; };
  }, [hasSplitRecords]);
  if (!on) return null;
  return (
    <Card title={<span title="memory fission">Split into two helpers</span>} sub="preview only, nothing changes" flush right={<Tag>Preview</Tag>}>
      {rep ? <FissionReport rep={rep} /> : <Empty>No split plan available for this team.</Empty>}
    </Card>
  );
}
