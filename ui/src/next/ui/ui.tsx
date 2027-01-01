import { forwardRef, useEffect, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { Currency, MoneyMap, Provenance } from "../data/types";
import { formatMinor, formatMoneyMap, moneySpoken } from "../lib/format";

type Variant = "primary" | "secondary" | "quiet";
export const Button = forwardRef<HTMLButtonElement,
  { variant?: Variant; size?: "sm" | "md" | "lg"; kbd?: string } & ButtonHTMLAttributes<HTMLButtonElement>>(
  function Button({ variant = "secondary", size = "md", className = "", kbd, children, type = "button", ...rest }, ref) {
    return (
      <button ref={ref} type={type} {...rest} className={`btn btn-${variant} btn-${size} ${className}`}>
        <span>{children}</span>
        {kbd && <kbd className="btn-kbd" aria-hidden="true">{kbd}</kbd>}
      </button>
    );
  });

/** Quiet provenance word beside a page title or section. Never a pill. */
export function Badge({ kind, title }: { kind: Provenance; title?: string }) {
  const cls = kind.toLowerCase().replace(/\s+/g, "-");
  return <span className={`badge badge-${cls}`} title={title}><i aria-hidden="true" />{kind}</span>;
}

export type StatusKind = "waiting" | "working" | "done" | "broken" | "asleep" | "proposed";
export function Status({ kind, children }: { kind: StatusKind; children: ReactNode }) {
  return <span className={`status status-${kind}`}><i aria-hidden="true" />{children}</span>;
}

export function Money({ minor, currency, map, found, sign, alwaysDecimals, className = "" }: {
  minor?: number;
  currency?: Currency;
  map?: MoneyMap;
  found?: boolean;
  sign?: boolean;
  alwaysDecimals?: boolean;
  className?: string;
}) {
  if (map) {
    const entries = Object.entries(map).filter(([, v]) => v !== 0);
    const text = formatMoneyMap(map, { alwaysDecimals });
    const spoken = entries.length ? entries.map(([c, v]) => moneySpoken(v, c)).join(" plus ") : "no amount";
    return (
      <span className={`money ${found ? "money-found" : ""} ${className}`}>
        <span aria-hidden="true">{text}</span>
        <span className="sr-only">{spoken}</span>
      </span>
    );
  }
  const m = minor ?? 0;
  const c = currency ?? "AED";
  return (
    <span className={`money ${found ? "money-found" : ""} ${className}`}>
      <span aria-hidden="true">{formatMinor(m, c, { sign, alwaysDecimals })}</span>
      <span className="sr-only">{(sign && m < 0 ? "minus " : "") + moneySpoken(m, c)}</span>
    </span>
  );
}

/** Tappable number button that opens the exact source rows summed into it. */
export function NumButton({ onClick, children, title, className = "", ...rest }:
  { onClick: () => void; children: ReactNode; title?: string; className?: string } & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onClick">) {
  return (
    <button type="button" onClick={onClick} title={title} className={`numlink ${className}`} {...rest}>
      {children}
    </button>
  );
}

export function PageHeader({ title, badge, badgeTitle, extraBadges, action, sub }: {
  title: string;
  badge?: Provenance;
  badgeTitle?: string;
  extraBadges?: { kind: Provenance; title?: string }[];
  action?: ReactNode;
  sub?: ReactNode;
}) {
  return (
    <header className="page-head">
      <div className="page-head-main">
        <div className="page-head-title">
          <h1 id="page-title" tabIndex={-1}>{title}</h1>
          {badge && <Badge kind={badge} title={badgeTitle} />}
          {extraBadges?.map((b) => <Badge key={b.kind} kind={b.kind} title={b.title} />)}
        </div>
        {sub && <p className="page-head-sub">{sub}</p>}
      </div>
      {action && <div className="page-head-action">{action}</div>}
    </header>
  );
}

/** Keys shown once, then they live in help. */
export function KeyHint({ id, children }: { id: string; children: ReactNode }) {
  const k = `mycelium.hint.${id}`;
  const [seen] = useState(() => { try { return localStorage.getItem(k) === "1"; } catch { return false; } });
  useEffect(() => { try { localStorage.setItem(k, "1"); } catch { /* private mode */ } }, [k]);
  if (seen && !new URLSearchParams(location.search).has("hints")) return null;
  return <p className="key-hint">{children}</p>;
}
