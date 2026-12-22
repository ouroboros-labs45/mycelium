const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const aed = new Intl.NumberFormat("en-AE", { style: "currency", currency: "AED", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const plain = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

/** ₹1,23,456.00 — Indian digit grouping. Accepts decimal strings (the API sends Money.amount as str). */
export function fmtInr(v: string | number | null | undefined): string {
  const n = typeof v === "string" ? Number(v) : v;
  return n == null || Number.isNaN(n) ? "—" : inr.format(n);
}

export function fmtMoney(m: { amount: string; currency: string } | null | undefined): string {
  if (!m) return "—";
  if (m.currency === "INR") return fmtInr(m.amount);
  if (m.currency === "AED") return aed.format(Number(m.amount));
  return `${m.currency} ${plain.format(Number(m.amount))}`;
}

export const fmtNum = (n: number): string => plain.format(n);

export function fmtUsd(n: number): string {
  if (n === 0) return "$0.00";
  return n < 0.01 ? `$${n.toFixed(5)}` : `$${n.toFixed(2)}`;
}

export function fmtTime(iso: string | undefined | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

export function fmtClock(iso: string | undefined | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleTimeString("en-IN", { hour12: false });
}

export const short = (s: string, n = 90): string => (s.length > n ? s.slice(0, n - 1) + "…" : s);

export const humanize = (s: string): string => s.replace(/[_.]/g, " ");

export function summarizePayload(p: Record<string, unknown>): string {
  const parts: string[] = [];
  for (const [k, v] of Object.entries(p)) {
    if (v == null || typeof v === "object") continue;
    parts.push(`${k}=${short(String(v), 28)}`);
    if (parts.length >= 4) break;
  }
  return parts.join("  ");
}

/** 0.4118 -> "41%" */
export const fmtPct = (v: number | null | undefined, digits = 0): string => (v == null ? "—" : `${(v * 100).toFixed(digits)}%`);

/** +12 / −30 with a real minus sign; for deltas. */
export function fmtDelta(n: number | null | undefined, digits = 0): string {
  if (n == null || Number.isNaN(n)) return "—";
  const s = Math.abs(n).toLocaleString("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: digits });
  return n > 0 ? `+${s}` : n < 0 ? `−${s}` : s;
}
