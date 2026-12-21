import { useMemo } from "react";
import type { Cell, DialName, OrgData } from "./types";
import { Card, Chip, Empty, ResidencyChip, Skeleton, StatusChip } from "./ui";

const LEVELS: DialName[] = ["SUGGEST", "APPROVE", "AUTO"];
const HINT: Record<DialName, string> = {
  SUGGEST: "Cell drafts, a human executes",
  APPROVE: "Cell executes after a human yes",
  AUTO: "Cell executes, human is notified and can reclaim",
};

function Dial({ value, onPick }: { value: number; onPick: (l: DialName) => void }) {
  return (
    <div className="dial" role="radiogroup">
      {LEVELS.map((l, i) => (
        <button key={l} role="radio" aria-checked={value === i} className={`dial-opt ${value === i ? `on on-${i}` : ""}`}
          title={HINT[l]} onClick={() => { if (value !== i) onPick(l); }}>{l.toLowerCase()}</button>
      ))}
    </div>
  );
}

function CellNode({ cell, org, kids, depth, onDial }: {
  cell: Cell; org: OrgData; kids: Map<string | null, Cell[]>; depth: number;
  onDial: (cell: Cell, capability: string, level: DialName) => void;
}) {
  const residency = org.partitions.find((p) => p.id === cell.partition_id)?.residency ?? "GLOBAL";
  const children = kids.get(cell.id) ?? [];
  return (
    <li>
      <div className="cell" data-depth={depth}>
        <div className="cell-top">
          <strong>{cell.name}</strong>
          <StatusChip status={cell.status} />
          <ResidencyChip r={residency} />
        </div>
        <div className="cell-meta">
          <Chip>{cell.role.replace("_", " ")}</Chip>
          <code>{cell.partition_id}</code>
          {cell.model && <span className="dim">{cell.model}</span>}
        </div>
        <div className="caps">
          {cell.capabilities.map((cap) => (
            <div key={cap} className="cap">
              <code className="cap-name">{cap}</code>
              <Dial value={cell.autonomy[cap] ?? 0} onPick={(l) => onDial(cell, cap, l)} />
            </div>
          ))}
        </div>
      </div>
      {children.length > 0 && (
        <ul className="tree">
          {children.map((c) => <CellNode key={c.id} cell={c} org={org} kids={kids} depth={depth + 1} onDial={onDial} />)}
        </ul>
      )}
    </li>
  );
}

export function OrgGraph({ org, error, onDial }: { org?: OrgData; error: string | null; onDial: (cell: Cell, cap: string, l: DialName) => void }) {
  const kids = useMemo(() => {
    const m = new Map<string | null, Cell[]>();
    for (const c of org?.cells ?? []) {
      const list = m.get(c.parent_id) ?? [];
      list.push(c);
      m.set(c.parent_id, list);
    }
    return m;
  }, [org]);
  const roots = org ? (org.cells.filter((c) => !c.parent_id || !org.cells.some((x) => x.id === c.parent_id))) : [];
  return (
    <Card title="Org graph" right={org && <span className="dim">{org.cells.length} cells</span>}>
      {!org ? (error ? <Empty>Can't reach the API: {error}</Empty> : <Skeleton />) :
        roots.length === 0 ? <Empty>No cells yet.</Empty> : (
          <ul className="tree root">
            {roots.map((c) => <CellNode key={c.id} cell={c} org={org} kids={kids} depth={0} onDial={onDial} />)}
          </ul>
        )}
      <p className="foot dim">Dials set how much a cell may do alone. Policy lines can still cap them.</p>
    </Card>
  );
}
