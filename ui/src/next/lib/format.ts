import type { Currency, Kind, MoneyMap } from "../data/types";

const num2 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const inr2 = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const inr0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

/** Format integer minor units + ISO currency. Always writes the currency code. */
export function formatMinor(minor: number, currency: Currency, opts: { alwaysDecimals?: boolean; sign?: boolean } = {}): string {
  const abs = Math.abs(minor);
  const major = abs / 100;
  const whole = abs % 100 === 0;
  const isInr = currency === "INR";
  const fmt = whole && !opts.alwaysDecimals
    ? (isInr ? inr0.format(major) : num0.format(major))
    : (isInr ? inr2.format(major) : num2.format(major));
  const prefix = opts.sign ? (minor < 0 ? "−" : "+") : (minor < 0 ? "−" : "");
  return `${prefix}${currency} ${fmt}`;
}

export function formatMoneyMap(m: MoneyMap, opts: { alwaysDecimals?: boolean } = {}): string {
  const entries = Object.entries(m).filter(([, v]) => v !== 0);
  if (!entries.length) return "No amount";
  return entries.map(([cur, v]) => formatMinor(v, cur, opts)).join(" + ");
}

const SPOKEN: Record<string, string> = {
  AED: "dirhams",
  KES: "Kenyan shillings",
  GBP: "pounds",
  INR: "rupees",
  USD: "dollars",
};

export function moneySpoken(minor: number, currency: Currency): string {
  const major = Math.abs(minor) / 100;
  const fmt = Math.abs(minor) % 100 === 0 ? num0.format(major) : num2.format(major);
  return `${fmt} ${SPOKEN[currency] ?? currency}`;
}

export function count(n: number): string {
  return num0.format(n);
}

export function pct(rate: number | null): string {
  if (rate == null) return "—";
  return `${Math.round(rate * 100)}%`;
}

export const KIND_LABEL: Record<Kind, string> = {
  unpaid_in: "Still owed to you",
  fee: "Fees above agreed rate",
  paid_late: "Paid late",
  late_out: "Delivered late to customers",
  late_in: "Delivered late by suppliers",
  unpaid_out: "Bills you owe",
};

export const KIND_ORDER: Kind[] = ["unpaid_in", "fee", "paid_late", "late_out", "late_in", "unpaid_out"];

export const TRUST_LABELS = ["Watch", "Draft", "Act after yes", "Act alone under a limit"] as const;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function shortDate(iso: string | null): string {
  if (!iso) return "Open";
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!m) return iso;
  return `${Number(m[3])} ${MONTHS[Number(m[2]) - 1] ?? m[2]}`;
}
