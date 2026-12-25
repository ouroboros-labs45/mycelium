import { capName } from "./capNames";
/** Display-only plain wording. Never feed these results back to the API: ids, types and values stay raw. */

const NAMES: Record<string, string> = {
  Council: "Team review",
  "Payout Reconciler": "Payout Checker",
  "Procurement Haggler": "The Bargainer",
  Orchestrator: "Coordinator",
  "Ratings Sleuth": "Complaints",
  "Prep Forecaster": "Kitchen planner",
  Udhaar: "Family credit",
  PolicyGuard: "the rules check",
  "Federate federate.v1": "Keep UAE data in UAE",
  "federate.v1": "Keep UAE data in UAE",
};

/** Rule id text to show: hidden when the evolution label already says it. */
export const ruleShown = (id: string | null | undefined): string => (!id || id === "federate.v1" ? "" : id);

/** Display name for a helper (cell) name. Keep the raw name in a title= next to it. */
export function helperName(raw: string | null | undefined): string {
  if (!raw) return "";
  const hit = NAMES[raw];
  if (hit) return hit;
  let s = raw;
  for (const [k, v] of Object.entries(NAMES)) s = s.replace(new RegExp(`(?<![\\w.-])${k.replace(/\./g, "\\.")}(?![\\w-])`, "g"), v);
  // a local helper for one shop is named "<helper> · <branch-slug>": show the shop's place name
  s = s.replace(/ · ((?:hyd|dubai|blr|bom|del)-[a-z0-9-]+)$/, (_, b: string) => ` · ${placeName(b)}`);
  return s;
}

// Boundaries that keep ids (cell_ab12, .cell-name, branch:x) untouched.
const B = "(?<![\\w:.\\-/])";
const E = "(?![\\w\\-:/]|\\.\\w)";
const swaps: [RegExp, string | ((m: string) => string)][] = [
  [/World Engine/g, "forecast check"],
  [/SYNTHETIC/g, "made-up"],
  [/Synthetic/g, "Made-up"],
  [/synthetic/g, "made-up"],
  [new RegExp(`${B}SUGGEST${E}`, "g"), "suggest-only"],
  [new RegExp(`${B}APPROVE${E}`, "g"), "ask-first"],
  [new RegExp(`${B}AUTO${E}`, "g"), "acts-alone"],
  [new RegExp(`${B}(Cell|cell)(s?)${E}`, "g"), (m) => (m[0] === "C" ? "Helper" : "helper") + (m.endsWith("s") ? "s" : "")],
  [new RegExp(`${B}organism${E}`, "gi"), "team"],
  [new RegExp(`${B}shadow${E}`, "gi"), "practice mode"],
  [new RegExp(`${B}ledger${E}`, "gi"), "decisions"],
  [new RegExp(`${B}dials?${E}`, "gi"), "setting"],
  [new RegExp(`${B}capabilit(y|ies)${E}`, "gi"), (m) => (m.toLowerCase().endsWith("y") ? "job" : "jobs")],
  [new RegExp(`${B}fission${E}`, "gi"), "split"],
  [/red line hit/gi, "blocked by a rule"],
  [new RegExp(`${B}Council${E}`, "g"), "Team review"],
  [new RegExp(`${B}Orchestrator${E}`, "g"), "Coordinator"],
  [new RegExp(`${B}Udhaar${E}`, "g"), "Family credit"],
  [new RegExp(`${B}PolicyGuard${E}`, "g"), "the rules check"],
  [/\bnet gross margin\b/gi, "gross margin"],
  [/\bINR\s?([+\-−]?)(?=\d)/g, (_m: string, sign?: string) => `${sign ?? ""}₹`],
  [/(\d+) partitions?/g, (m) => m.replace(/partitions?/, "data areas")],
];

const AREAS: Record<string, string> = {
  "hyd-banjara": "Banjara Hills", "hyd-gachibowli": "Gachibowli",
  "hyd-tolichowki": "Tolichowki", "hyd-kondapur": "Kondapur", "dubai-karama": "Karama, Dubai",
};
const CITY: Record<string, string> = { hyd: "Hyderabad", dubai: "Dubai" };
const DEPTS: Record<string, string> = { finance: "Accounts", kitchen: "Kitchen", procurement: "Buying", customer: "Customers", compliance: "Tax and rules" };
const cap = (w: string) => (w ? w[0].toUpperCase() + w.slice(1) : w);
/** Plain place name for a partition / outlet id: "branch:dubai-karama" → "Dubai, Karama". */
export function placeName(id: string | null | undefined): string {
  if (!id) return "";
  const raw = id.trim();
  if (raw === "global") return "All shops";
  const dept = raw.match(/^dept:(.+)$/);
  if (dept) return DEPTS[dept[1]] ?? cap(dept[1].replace(/[-_]/g, " "));
  const slug = raw.replace(/^branch:/, "").toLowerCase();
  if (AREAS[slug]) return AREAS[slug];
  const [city, ...rest] = slug.split("-");
  if (CITY[city] && rest.length) return city === "hyd" ? rest.map(cap).join(" ") : `${rest.map(cap).join(" ")}, ${CITY[city]}`;
  return raw.startsWith("branch:") ? rest.length ? rest.map(cap).join(" ") : cap(slug) : raw;
}

/** Public-facing work never names real delivery apps. */
export function appName(raw: string | null | undefined): string {
  const r = (raw ?? "").toLowerCase();
  if (r.startsWith("zom")) return "Delivery app A";
  if (r.startsWith("swi") || r.startsWith("swg")) return "Delivery app B";
  if (r === "delivery app a" || r === "appa") return "Delivery app A";
  if (r === "delivery app b" || r === "appb") return "Delivery app B";
  return raw ? "the delivery app" : "";
}
/** "ZOM-TOL-261218-0206" → "Order #0206". */
export function orderShort(id: string | null | undefined): string {
  if (!id) return "";
  const m = id.match(/(\d{3,})$/);
  return m ? `Order #${m[1]}` : id;
}

/** Careful word swap for free text shown to people. */
export function plainText(s: string | null | undefined): string {
  if (!s) return s ?? "";
  let out = helperName(s);
  for (const [re, to] of swaps) out = out.replace(re, to as string);
  out = out.replace(/\b(?:ZOM|SWG|SWI|DIR)-[A-Z]{3}-\d{6}-(\d{3,})\b/g, "#$1");
  out = out.replace(/\bzomato\b/gi, "Delivery app A").replace(/\bswiggy\b/gi, "Delivery app B");
  out = out.replace(/\baggregator commission\b/gi, "delivery app commission").replace(/\baggregators?\b/gi, "delivery app");
  out = out.replace(/\bPayout leakage\b/g, "Short payments").replace(/\bpayout leakage\b/g, "short payments");
  out = out.replace(/\bOwner gated\b/g, "Needs your yes").replace(/\bdistinct items?\b/g, "different notes");
  out = out.replace(/\[?branch:([a-z]+-[a-z-]+)\]?/g, (_m, slug: string) => placeName(`branch:${slug}`));
  out = out.replace(/\b(?:hyd|dubai)-[a-z]+\b/g, (m) => placeName(m));
  out = out.replace(/\b(?:prep|payout|udhaar|procurement|ratings|compliance|price|vat|pricing)\.[a-z_]+\b/g, (m) => `“${capName(m)}”`);
  return out;
}

/** Display-only: hide real delivery-app names in any text (stored records stay as they are). */
export function maskApps(s: string): string {
  return s
    .replace(/([-_])zomato/gi, "$1appA").replace(/([-_])swiggy/gi, "$1appB")
    .replace(/zomato/gi, "Delivery app A").replace(/swiggy/gi, "Delivery app B")
    .replace(/\bZOM-(?=[A-Z]{3}-\d)/g, "A-").replace(/\bSW[IG]-(?=[A-Z]{3}-\d)/g, "B-");
}
/** Deep copy with every string passed through maskApps. */
export function maskDeep<T>(x: T): T {
  if (typeof x === "string") return maskApps(x) as unknown as T;
  if (Array.isArray(x)) return x.map((v) => maskDeep(v)) as unknown as T;
  if (x && typeof x === "object") return Object.fromEntries(Object.entries(x as Record<string, unknown>).map(([k, v]) => [k, maskDeep(v)])) as T;
  return x;
}
