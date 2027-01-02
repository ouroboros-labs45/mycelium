// Sample bundles for the three contract samples: vendor (KES), repair (AED), distributor (GBP).
// Live first: each bundle is rebuilt from the engine's /api/next/* routes (data/live.ts). The frozen JSON is an
// earlier run of the same engine (scripts/next/redesign_samples.py) and stays on screen if the engine can't be reached.
import { useEffect, useSyncExternalStore } from "react";
import { fetchLiveBundle } from "./live";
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

export type DataSource =
  | { kind: "loading" }
  | { kind: "live" }
  | { kind: "frozen"; reason: string };

const live = new Map<SampleId, SampleBundle>();
const source = new Map<SampleId, DataSource>();
const inflight = new Set<SampleId>();
const subs = new Set<() => void>();
let version = 0;
const bump = () => {
  version += 1;
  subs.forEach((f) => f());
};

function loadLive(id: SampleId) {
  if (live.has(id) || inflight.has(id)) return;
  inflight.add(id);
  source.set(id, { kind: "loading" });
  bump();
  fetchLiveBundle(id, SAMPLES[id])
    .then((b) => {
      live.set(id, b);
      source.set(id, { kind: "live" });
    })
    .catch((e: unknown) => {
      const reason = e instanceof Error && e.name !== "AbortError" ? e.message : "The engine took too long to answer.";
      source.set(id, { kind: "frozen", reason });
    })
    .finally(() => {
      inflight.delete(id);
      bump();
    });
}

/** Starts the live load for a sample and re-renders the caller when it lands. Returns where the numbers come from. */
export function useLiveSample(id: SampleId): DataSource {
  useSyncExternalStore(
    (f) => {
      subs.add(f);
      return () => subs.delete(f);
    },
    () => version,
  );
  useEffect(() => {
    if (new URLSearchParams(location.search).has("frozen")) {
      source.set(id, { kind: "frozen", reason: "Asked for the saved run." });
      bump();
      return;
    }
    loadLive(id);
  }, [id]);
  return source.get(id) ?? { kind: "loading" };
}

const cache = new WeakMap<SampleBundle, IndexedSample>();

export function getSample(id: SampleId): IndexedSample {
  const bundle = live.get(id) ?? SAMPLES[id] ?? SAMPLES.repair;
  const hit = cache.get(bundle);
  if (hit) return hit;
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
  cache.set(bundle, idx);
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
