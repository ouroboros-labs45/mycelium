import { useMemo } from "react";
import type { Cell, DialName, EvolutionRecord, OrgData } from "./types";
import { Card, Chip, Empty, ResidencyChip, Skeleton, StatusChip } from "./ui";
import { evoLabel } from "./EvolutionPanel";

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

interface Evo { edge: Map<string, EvolutionRecord[]>; proposed: Map<string, EvolutionRecord[]>; open: (id: string) => void }

/** The badge that sits on the dashed edge between a parent and a cell its evolution created. */
function EdgeBadge({ rec, open }: { rec: EvolutionRecord; open: (id: string) => void }) {
  const dead = rec.status === "reverted";
  return (
    <button className={`edge-badge ${dead ? "dead" : rec.status === "proposed" ? "prop" : ""}`} onClick={() => open(rec.id)}
      title={`${evoLabel(rec.kind)} (${rec.status}) · ${rec.rule_id}: open the reason, checks and evidence`}>
      {evoLabel(rec.kind)}{dead && " · reverted"}
    </button>
  );
}

function CellNode({ cell, org, kids, depth, onDial, evo, hl }: {
  cell: Cell; org: OrgData; kids: Map<string | null, Cell[]>; depth: number;
  onDial: (cell: Cell, capability: string, level: DialName) => void; evo: Evo; hl?: Set<string>;
}) {
  const residency = org.partitions.find((p) => p.id === cell.partition_id)?.residency ?? "GLOBAL";
  const children = kids.get(cell.id) ?? [];
  const edgeRecs = evo.edge.get(cell.id) ?? [];
  const proposed = evo.proposed.get(cell.id) ?? [];
  return (
    <li className={edgeRecs.length ? "has-edge" : ""}>
      {edgeRecs.map((r) => <EdgeBadge key={r.id} rec={r} open={evo.open} />)}
      <div className={`cell ${hl?.has(cell.id) ? "hl" : ""}`} data-depth={depth}>
        <div className="cell-top">
          <strong>{cell.name}</strong>
          <StatusChip status={cell.status} />
          <ResidencyChip r={residency} />
          {proposed.map((r) => (
            <button key={r.id} className="chip chip-amber chip-btn" onClick={() => evo.open(r.id)} title="A restructure is waiting for the owner's yes">
              {evoLabel(r.kind)} proposed
            </button>
          ))}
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
          {children.map((c) => <CellNode key={c.id} cell={c} org={org} kids={kids} depth={depth + 1} onDial={onDial} evo={evo} hl={hl} />)}
        </ul>
      )}
    </li>
  );
}

export function OrgGraph({ org, error, onDial, evolution, onOpenEvolution, hl, replayLabel }: {
  org?: OrgData; error: string | null; onDial: (cell: Cell, cap: string, l: DialName) => void;
  evolution?: EvolutionRecord[]; onOpenEvolution: (id: string) => void;
  hl?: Set<string>; replayLabel?: string;
}) {
  const evo = useMemo<Evo>(() => {
    const edge = new Map<string, EvolutionRecord[]>();
    const proposed = new Map<string, EvolutionRecord[]>();
    const push = (m: Map<string, EvolutionRecord[]>, id: string, r: EvolutionRecord) => m.set(id, [...(m.get(id) ?? []), r]);
    for (const r of evolution ?? []) {
      if (r.status === "proposed") r.subject_cell_ids.forEach((id) => push(proposed, id, r));
      else r.result_cell_ids.forEach((id) => push(edge, id, r));
    }
    return { edge, proposed, open: onOpenEvolution };
  }, [evolution, onOpenEvolution]);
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
    <Card title="Org graph" right={org && <span className="dim">{replayLabel && <Chip tone="violet">{replayLabel}</Chip>} {org.cells.length} cells</span>}>
      {!org ? (error ? <Empty>Can't reach the API: {error}</Empty> : <Skeleton />) :
        roots.length === 0 ? <Empty>No cells yet.</Empty> : (
          <ul className="tree root">
            {roots.map((c) => <CellNode key={c.id} cell={c} org={org} kids={kids} depth={0} onDial={onDial} evo={evo} hl={hl} />)}
          </ul>
        )}
      <p className="foot dim">Dials set how much a cell may do alone. Policy lines can still cap them.</p>
    </Card>
  );
}
