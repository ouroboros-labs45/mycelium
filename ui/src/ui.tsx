import { useEffect, useRef, useState, type ReactNode } from "react";

export function Chip({ children, tone = "neutral", title }: { children: ReactNode; tone?: string; title?: string }) {
  return <span className={`chip chip-${tone}`} title={title}>{children}</span>;
}

const STATUS_TONE: Record<string, string> = {
  proposed: "blue", pending: "amber", approved: "green", auto: "auto", executed: "green",
  rejected: "red", denied: "red", active: "green", hibernating: "hibernate", merged: "neutral", retired: "neutral",
};
export const StatusChip = ({ status }: { status: string }) => <Chip tone={STATUS_TONE[status] ?? "neutral"}>{status}</Chip>;

const VERDICT_TONE: Record<string, string> = { allow: "green", require_approval: "amber", deny: "red" };
export const VerdictChip = ({ verdict }: { verdict: string }) => (
  <Chip tone={VERDICT_TONE[verdict] ?? "neutral"}>{verdict.replace("_", " ")}</Chip>
);

export const ResidencyChip = ({ r }: { r: string }) => <Chip tone={r === "UAE" ? "violet" : r === "IN" ? "orange" : "neutral"} title="data residency">{r}</Chip>;

export function Card({ title, right, children, className = "" }: { title: string; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      <header className="card-h"><h2>{title}</h2>{right && <div className="card-r">{right}</div>}</header>
      {children}
    </section>
  );
}

export const Empty = ({ children }: { children: ReactNode }) => <p className="empty">{children}</p>;
export const Skeleton = ({ lines = 3 }: { lines?: number }) => (
  <div className="skeleton" aria-busy="true">{Array.from({ length: lines }, (_, i) => <div key={i} className="sk-line" style={{ width: `${95 - i * 12}%` }} />)}</div>
);

/** Modal that asks for a reason (used for dial changes + rejections). */
export function ReasonDialog({ title, body, confirmLabel, tone = "primary", optional = false, onConfirm, onCancel }: {
  title: string; body?: ReactNode; confirmLabel: string; tone?: "primary" | "danger"; optional?: boolean;
  onConfirm: (reason: string) => Promise<void> | void; onCancel: () => void;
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
  const submit = async () => { setBusy(true); try { await onConfirm(reason.trim()); } finally { setBusy(false); } };
  return (
    <div className="modal-bg" onMouseDown={(e) => { if (e.target === e.currentTarget) onCancel(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <h3>{title}</h3>
        {body && <div className="modal-body">{body}</div>}
        <label className="lbl" htmlFor="reason">Reason{optional ? ", optional" : ""} (kept in the audit trail)</label>
        <textarea id="reason" ref={ref} value={reason} rows={3} placeholder="Why?" onChange={(e) => setReason(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && ok) void submit(); }} />
        <div className="modal-actions">
          <button className="btn" onClick={onCancel} disabled={busy}>Cancel</button>
          <button className={`btn ${tone === "danger" ? "btn-danger" : "btn-primary"}`} disabled={!ok} onClick={() => void submit()}>{busy ? "…" : confirmLabel}</button>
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
        <div key={t.id} className={`toast toast-${t.kind}`} onClick={() => dismiss(t.id)} role="status">{t.msg}</div>
      ))}
    </div>
  );
}
