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
  [/(\d+) partitions?/g, (m) => m.replace(/partitions?/, "data areas")],
];

/** Careful word swap for free text shown to people. */
export function plainText(s: string | null | undefined): string {
  if (!s) return s ?? "";
  let out = helperName(s);
  for (const [re, to] of swaps) out = out.replace(re, to as string);
  return out;
}
