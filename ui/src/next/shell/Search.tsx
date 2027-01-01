import { useEffect, useMemo, useRef, useState } from "react";
import { useRoute } from "../lib/router";
import { getSample } from "../data/samples";
import { useStore } from "../lib/store";
import { formatMinor, formatMoneyMap } from "../lib/format";

type Hit = { kind: "Page" | "Helper" | "Finding" | "Decision"; label: string; meta?: string; to: string };

const pages: Hit[] = [
  { kind: "Page", label: "Past", meta: "What you missed + The Rewind", to: "/past" },
  { kind: "Page", label: "Today", meta: "What needs your yes", to: "/today" },
  { kind: "Page", label: "Ahead", meta: "What could happen", to: "/ahead" },
  { kind: "Page", label: "Team", meta: "Who does the work", to: "/team" },
  { kind: "Page", label: "Settings", meta: "Memory, rules, connections (CONCEPT)", to: "/settings" },
];

/** One search box for pages, helpers, findings and decisions. Native <dialog>: focus trap, Esc, inert page. */
export function Search({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [q, setQ] = useState("");
  const [i, setI] = useState(0);
  const { go } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const splitActive = useStore((s) => s.splitActive[s.sample]);

  const all = useMemo<Hit[]>(() => {
    const { bundle } = getSample(sampleId);
    const work = splitActive ? bundle.work_after_split : bundle.work_before_split;
    const grow = splitActive ? bundle.grow_after_split : bundle.grow_before_split;
    return [
      ...pages,
      ...grow.helpers.map((h) => ({
        kind: "Helper" as const,
        label: h.name,
        meta: `${h.rows} rows · ${formatMoneyMap(h.money)}`,
        to: `/team/${h.uid}`,
      })),
      ...bundle.rewind.findings.map((f) => ({
        kind: "Finding" as const,
        label: f.claim,
        meta: f.money_text,
        to: `/past/${f.uid}`,
      })),
      ...work.drafts.map((d) => ({
        kind: "Decision" as const,
        label: `${d.job.who} — ${d.job.work}`,
        meta: formatMinor(d.job.money, d.job.currency),
        to: `/today/${d.uid}`,
      })),
    ];
  }, [sampleId, splitActive]);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { d.showModal(); setQ(""); setI(0); }
    if (!open && d.open) d.close();
  }, [open]);

  const hits = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return pages;
    return all.filter((h) => (h.label + " " + (h.meta ?? "")).toLowerCase().includes(s)).slice(0, 12);
  }, [q, all]);

  const pick = (h: Hit) => { onClose(); go(h.to); };

  return (
    <dialog ref={ref} className="search" aria-label="Search" onClose={onClose}
      onClick={(e) => { if (e.target === ref.current) onClose(); }}>
      <div className="search-box">
        <input autoFocus value={q} placeholder="Search pages, helpers, findings, counterparties"
          role="combobox" aria-expanded="true" aria-controls="search-list" aria-activedescendant={hits[i] ? `hit-${i}` : undefined}
          onChange={(e) => { setQ(e.target.value); setI(0); }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") { e.preventDefault(); setI((x) => Math.min(x + 1, hits.length - 1)); }
            if (e.key === "ArrowUp") { e.preventDefault(); setI((x) => Math.max(x - 1, 0)); }
            if (e.key === "Enter" && hits[i]) { e.preventDefault(); pick(hits[i]); }
          }} />
        <ul id="search-list" role="listbox" className="search-list">
          {hits.map((h, n) => (
            <li key={h.kind + h.to} id={`hit-${n}`} role="option" aria-selected={n === i}
              className="search-hit" onMouseMove={() => setI(n)} onClick={() => pick(h)}>
              <span className="search-kind">{h.kind}</span>
              <span className="search-label">{h.label}</span>
              {h.meta && <span className="search-meta">{h.meta}</span>}
            </li>
          ))}
          {!hits.length && <li className="search-empty">Nothing matching “{q}”. Try a customer name, helper, or amount.</li>}
        </ul>
      </div>
    </dialog>
  );
}
