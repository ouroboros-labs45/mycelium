import { useEffect, useRef, useState, type ReactNode } from "react";
import type { DialName } from "./types";

export function Chip({ children, tone = "neutral", title }: { children: ReactNode; tone?: string; title?: string }) {
  return <span className={`chip chip-${tone}`} title={title}>{children}</span>;
}

export function Tag({ children, className = "", title }: { children: ReactNode; className?: string; title?: string }) {
  return <span className={`tag ${className}`} title={title}>{children}</span>;
}

export type DotTone = "accent" | "wait" | "redline" | "memory" | "idle";
export function Dot({ tone = "idle" }: { tone?: DotTone }) {
  return <i className={`dot dot-${tone}`} aria-hidden />;
}

export interface TabItem<T extends string = string> {
  value: T;
  label: ReactNode;
  count?: number;
}

export function Tabs<T extends string>({
  items,
  value,
  onChange,
  className = "",
  label = "Tabs",
}: {
  items: readonly TabItem<T>[];
  value: T;
  onChange: (v: T) => void;
  className?: string;
  label?: string;
}) {
  return (
    <div className={`tabs-list ${className}`} role="tablist" aria-label={label}>
      {items.map((it) => {
        const active = value === it.value;
        return (
          <button
            key={it.value}
            type="button"
            role="tab"
            aria-selected={active}
            className={`tab-btn ${active ? "on" : ""}`}
            onClick={() => onChange(it.value)}
          >
            <span>{it.label}</span>
            {it.count != null && it.count > 0 && <span className="tab-count">{it.count}</span>}
          </button>
        );
      })}
    </div>
  );
}

export const DIAL_LEVELS: DialName[] = ["SUGGEST", "APPROVE", "AUTO"];
/** Plain words for the three levels of "how much it may do alone". The code name stays in the hover. */
export const DIAL_WORD: Record<DialName, string> = { SUGGEST: "Suggests", APPROVE: "Asks first", AUTO: "Acts alone" };
const DIAL_HINT: Record<DialName, string> = {
  SUGGEST: "Suggests only: the helper drafts, you do it (dial: SUGGEST)",
  APPROVE: "Asks first: the helper acts after your yes (dial: APPROVE)",
  AUTO: "Acts alone: the helper acts and tells you, and you can take it back (dial: AUTO)",
};

export function Dial({
  level,
  locked = false,
  lockReason,
  readOnly = false,
  onPick,
}: {
  level: number;
  locked?: boolean;
  lockReason?: string;
  readOnly?: boolean;
  onPick?: (l: DialName) => void;
}) {
  const interactive = !locked && !readOnly && !!onPick;
  return (
    <div
      className={`dial ${locked ? "lock" : ""} ${readOnly ? "ro" : ""}`}
      role="radiogroup"
      aria-disabled={locked || undefined}
      title={locked ? lockReason : "How much it may do alone (dial)"}
    >
      {DIAL_LEVELS.map((l, i) => {
        const active = !locked && level === i;
        return (
          <button
            key={l}
            type="button"
            role="radio"
            aria-checked={active}
            disabled={locked}
            tabIndex={readOnly ? -1 : undefined}
            className={`dial-opt ${active ? "on" : ""}`}
            title={locked ? lockReason : DIAL_HINT[l]}
            onClick={() => {
              if (interactive && level !== i) onPick!(l);
            }}
          >
            {DIAL_WORD[l]}
          </button>
        );
      })}
    </div>
  );
}

const STATUS_TONE: Record<string, string> = {
  proposed: "amber",
  pending: "amber",
  approved: "green",
  auto: "green",
  executed: "green",
  active: "green",
  rejected: "red",
  denied: "red",
  hibernating: "neutral",
  merged: "neutral",
  retired: "neutral",
  applied: "violet",
  reverted: "neutral",
};

const STATUS_LABEL: Record<string, string> = {
  proposed: "Drafted",
  pending: "Needs you",
  approved: "Approved",
  auto: "Done alone",
  executed: "Executed",
  active: "Active",
  rejected: "Rejected",
  denied: "Denied",
  hibernating: "Resting",
  merged: "Joined back",
  retired: "Retired",
  applied: "Done · can undo",
  reverted: "Reverted",
};

function sentenceCase(s: string): string {
  const clean = s.replace(/[_.]/g, " ");
  return clean ? clean[0].toUpperCase() + clean.slice(1) : clean;
}

export const StatusChip = ({
  status,
  label,
  tone,
}: {
  status: string;
  label?: string;
  tone?: string;
}) => (
  <Chip tone={tone ?? STATUS_TONE[status] ?? "neutral"} title={`status: ${status}`}>
    {label ?? STATUS_LABEL[status] ?? sentenceCase(status)}
  </Chip>
);

const VERDICT_TONE: Record<string, string> = {
  allow: "green",
  require_approval: "amber",
  deny: "red",
};

const VERDICT_LABEL: Record<string, string> = {
  allow: "Allowed",
  require_approval: "Needs your yes",
  deny: "Blocked",
};

export const VerdictChip = ({
  verdict,
  humanOnly = false,
}: {
  verdict: string;
  humanOnly?: boolean;
}) => (
  <Chip tone={humanOnly ? "red" : (VERDICT_TONE[verdict] ?? "neutral")} title={`policy verdict: ${verdict}`}>
    {humanOnly ? "Human only" : (VERDICT_LABEL[verdict] ?? sentenceCase(verdict))}
  </Chip>
);

export const ResidencyChip = ({ r }: { r: string }) => (
  <span className="mono-sm dim" title="Where the data is kept (data residency)">{r}</span>
);

export function Card({
  title,
  sub,
  right,
  foot,
  flush = false,
  children,
  className = "",
}: {
  title: ReactNode;
  sub?: ReactNode;
  right?: ReactNode;
  foot?: ReactNode;
  flush?: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${flush ? "card-flush" : ""} ${className}`}>
      <header className="card-h">
        <div className="card-h-l">
          <h2>{title}</h2>
          {sub && <span className="card-sub">{sub}</span>}
        </div>
        {right && <div className="card-r">{right}</div>}
      </header>
      <div className="card-b">{children}</div>
      {foot && <footer className="card-f">{foot}</footer>}
    </section>
  );
}

/** Closed by default. Technical detail lives here and nowhere else in the inside view. */
export function JudgeDetails({ children, label = "Show the details" }: { children: ReactNode; label?: string }) {
  return (
    <details className="judge-details">
      <summary>{label}</summary>
      <div className="judge-body">{children}</div>
    </details>
  );
}

export const Empty = ({ children, action }: { children: ReactNode; action?: ReactNode }) => (
  <div className="empty">
    <p>{children}</p>
    {action && <div className="empty-act">{action}</div>}
  </div>
);

export const Skeleton = ({ lines = 3 }: { lines?: number }) => (
  <div className="skeleton" aria-busy="true">
    {Array.from({ length: lines }, (_, i) => (
      <div key={i} className="sk-row">
        <span className="faint">—</span>
      </div>
    ))}
  </div>
);

/** Modal that asks for a reason (used for "how much it may do alone" changes + rejections). */
export function ReasonDialog({
  title,
  body,
  confirmLabel,
  tone = "primary",
  optional = false,
  onConfirm,
  onCancel,
}: {
  title: string;
  body?: ReactNode;
  confirmLabel: string;
  tone?: "primary" | "danger";
  optional?: boolean;
  onConfirm: (reason: string) => Promise<void> | void;
  onCancel: () => void;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { ref.current?.focus(); }, []);
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape") onCancel(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onCancel]);
  const ok = (optional || reason.trim().length > 0) && !busy;
  const submit = async () => {
    setBusy(true);
    try { await onConfirm(reason.trim()); } finally { setBusy(false); }
  };
  return (
    <div className="modal-bg" onMouseDown={(e) => { if (e.target === e.currentTarget) onCancel(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <h3 className="modal-title">{title}</h3>
        {body && <div className="modal-body">{body}</div>}
        <label className="lbl" htmlFor="reason">Reason{optional ? ", optional" : ""} (kept in the decision history)</label>
        <textarea
          id="reason"
          ref={ref}
          value={reason}
          rows={3}
          placeholder="Why?"
          onChange={(e) => setReason(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && ok) void submit(); }}
        />
        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onCancel} disabled={busy}>Cancel</button>
          <button
            type="button"
            className={`btn ${tone === "danger" ? "btn-danger" : "btn-primary"}`}
            disabled={!ok}
            onClick={() => void submit()}
          >
            {busy ? "Working…" : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export interface Toast { id: number; msg: string; kind: "ok" | "err" }
export function Toasts({ toasts, dismiss }: { toasts: Toast[]; dismiss: (id: number) => void }) {
  return (
    <div className="toasts" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast-${t.kind}`} onClick={() => dismiss(t.id)} role="status">
          <Dot tone={t.kind === "err" ? "redline" : "accent"} />
          <span>{t.msg}</span>
        </div>
      ))}
    </div>
  );
}
