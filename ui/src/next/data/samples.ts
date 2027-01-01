// Contract sample bundles generated directly by the real engine (origin/next/rewind-dreams)
// on the three contract samples: vendor (KES), repair (AED), distributor (GBP).
import vendorRaw from "./samples/vendor.json";
import repairRaw from "./samples/repair.json";
import distributorRaw from "./samples/distributor.json";
import type { CatchRow, ContractFinding, ContractHelper, SampleBundle, SampleId } from "./types";

export const SAMPLES: Record<SampleId, SampleBundle> = {
  vendor: vendorRaw as unknown as SampleBundle,
  repair: repairRaw as unknown as SampleBundle,
  distributor: distributorRaw as unknown as SampleBundle,
};

export const SAMPLE_ORDER: { id: SampleId; short: string; scale: string; currency: string }[] = [
  { id: "vendor", short: "Street vendor", scale: "1 person", currency: "KES" },
  { id: "repair", short: "Repair shop", scale: "12 people", currency: "AED" },
  { id: "distributor", short: "Distributor", scale: "200 people", currency: "GBP" },
];

export interface IndexedSample {
  bundle: SampleBundle;
  catchByUid: Map<string, CatchRow>;
  catchById: Map<string, CatchRow>;
  findingByUid: Map<string, ContractFinding>;
  findingByJobId: Map<string, ContractFinding>;
  totalChecked: number;
  totalClean: number;
}

const cache = new Map<SampleId, IndexedSample>();

export function getSample(id: SampleId): IndexedSample {
  const hit = cache.get(id);
  if (hit) return hit;
  const bundle = SAMPLES[id] ?? SAMPLES.repair;
  const catchByUid = new Map<string, CatchRow>();
  const catchById = new Map<string, CatchRow>();
  for (const c of bundle.rewind.catches) {
    catchByUid.set(c.uid, c);
    catchById.set(c.id, c);
  }
  const findingByUid = new Map<string, ContractFinding>();
  const findingByJobId = new Map<string, ContractFinding>();
  for (const f of bundle.rewind.findings) {
    findingByUid.set(f.uid, f);
    findingByJobId.set(f.next_step.job_id, f);
  }
  const totalChecked = Object.values(bundle.rewind.checked).reduce((a, b) => a + b, 0);
  const totalClean = Object.values(bundle.rewind.clean).reduce((a, b) => a + b, 0);
  const idx: IndexedSample = { bundle, catchByUid, catchById, findingByUid, findingByJobId, totalChecked, totalClean };
  cache.set(id, idx);
  return idx;
}

/** Exact rows summed into a helper's total, respecting whether a split is active. */
export function rowsForHelper(helper: ContractHelper, idx: IndexedSample, splitActive: boolean): CatchRow[] {
  const kindSet = new Set(helper.kinds);
  const baseName = helper.parent || helper.name;
  return idx.bundle.rewind.catches.filter((c) => {
    if (c.helper !== baseName) return false;
    if (!splitActive) return true;
    return kindSet.has(c.kind);
  });
}

/** Exact findings owned by a helper, respecting whether a split is active. */
export function findingsForHelper(helper: ContractHelper, idx: IndexedSample, splitActive: boolean): ContractFinding[] {
  const kindSet = new Set(helper.kinds);
  const baseName = helper.parent || helper.name;
  return idx.bundle.rewind.findings.filter((f) => {
    if (f.helper !== baseName) return false;
    if (!splitActive) return true;
    return kindSet.has(f.kind);
  });
}

/** Exact rows summed into the headline (unpaid_in + fee). */
export function rowsForHeadline(idx: IndexedSample, kind?: "unpaid_in" | "fee"): CatchRow[] {
  if (kind) return idx.bundle.rewind.catches.filter((c) => c.kind === kind);
  return idx.bundle.rewind.catches.filter((c) => c.kind === "unpaid_in" || c.kind === "fee");
}

/** Exact rows summed into any finding kind total. */
export function rowsForKind(idx: IndexedSample, kind: string): CatchRow[] {
  return idx.bundle.rewind.catches.filter((c) => c.kind === kind);
}
