// Session store kept in sessionStorage per docs/ui-contract.md.
// Tracks active contract sample (vendor | repair | distributor), decision verdicts, edits, and split state.
import { useSyncExternalStore } from "react";
import type { DecisionState, SampleId } from "../data/types";

const STORAGE_KEY = "mycelium.next.session.v1";

export interface DecisionOverride {
  state: DecisionState;
  reason?: string;
  draft?: string;
  edited?: boolean;
}

export interface SessionState {
  sample: SampleId;
  decisions: Record<string, DecisionOverride>; // key: `${sample}:${uid}`
  splitActive: Record<SampleId, boolean>;
  splitRefused: Record<SampleId, boolean>;
}

function validSample(v: string | null): SampleId | null {
  return v === "vendor" || v === "repair" || v === "distributor" ? v : null;
}

function initState(): SessionState {
  const q = new URLSearchParams(location.search);
  const qSample = validSample(q.get("sample"));
  const qSplit = q.get("split");
  const defaults: SessionState = {
    sample: qSample ?? "repair",
    decisions: {},
    splitActive: {
      vendor: qSplit !== "proposal",
      repair: qSplit !== "proposal",
      distributor: qSplit !== "proposal",
    },
    splitRefused: { vendor: false, repair: false, distributor: false },
  };
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<SessionState>;
      return {
        sample: qSample ?? validSample(parsed.sample ?? null) ?? defaults.sample,
        decisions: parsed.decisions ?? {},
        splitActive: qSplit
          ? defaults.splitActive
          : { ...defaults.splitActive, ...(parsed.splitActive ?? {}) },
        splitRefused: { ...defaults.splitRefused, ...(parsed.splitRefused ?? {}) },
      };
    }
  } catch {
    /* ignore storage errors */
  }
  return defaults;
}

let state: SessionState = initState();
const subs = new Set<() => void>();

function save(next: SessionState) {
  state = next;
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    /* private mode */
  }
  subs.forEach((f) => f());
}

const dkey = (sample: SampleId, uid: string) => `${sample}:${uid}`;

export const store = {
  getState: () => state,
  setSample(sample: SampleId) {
    if (state.sample === sample) return;
    save({ ...state, sample });
  },
  decide(sample: SampleId, uid: string, verdict: DecisionState, extra: { reason?: string; draft?: string; edited?: boolean } = {}) {
    const k = dkey(sample, uid);
    save({ ...state, decisions: { ...state.decisions, [k]: { ...state.decisions[k], state: verdict, ...extra } } });
  },
  saveDraft(sample: SampleId, uid: string, draft: string, edited: boolean) {
    const k = dkey(sample, uid);
    const cur = state.decisions[k] ?? { state: "waiting" as const };
    save({ ...state, decisions: { ...state.decisions, [k]: { ...cur, draft, edited } } });
  },
  undoDecision(sample: SampleId, uid: string) {
    const k = dkey(sample, uid);
    const { [k]: _, ...rest } = state.decisions;
    save({ ...state, decisions: rest });
  },
  acceptSplit(sample: SampleId) {
    save({
      ...state,
      splitActive: { ...state.splitActive, [sample]: true },
      splitRefused: { ...state.splitRefused, [sample]: false },
    });
  },
  undoSplit(sample: SampleId) {
    save({
      ...state,
      splitActive: { ...state.splitActive, [sample]: false },
      splitRefused: { ...state.splitRefused, [sample]: false },
    });
  },
  refuseSplit(sample: SampleId) {
    save({
      ...state,
      splitActive: { ...state.splitActive, [sample]: false },
      splitRefused: { ...state.splitRefused, [sample]: true },
    });
  },
};

export function useStore<T>(pick: (s: SessionState) => T): T {
  return useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => pick(state));
}

export function decisionKey(sample: SampleId, uid: string): string {
  return dkey(sample, uid);
}
