// Live data: builds the same SampleBundle the frozen JSON holds, straight from the engine's /api/next/* routes.
// It mirrors scripts/next/redesign_samples.py (same session, same slimming), so the screens read one shape either way.
// If any call fails, the caller keeps the frozen engine run on screen.
import type { SampleBundle, SampleId } from "./types";

type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

const BASE = "/api/next";
const TIMEOUT_MS = 30000;

async function call(path: string, body?: unknown, signal?: AbortSignal): Promise<Json> {
  const res = await fetch(BASE + path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!res.ok) {
    let detail = `The engine answered ${res.status}.`;
    try {
      const j = await res.json();
      if (typeof j?.detail === "string") detail = j.detail;
    } catch {
      /* not JSON */
    }
    throw new Error(detail);
  }
  return res.json();
}

const pick = (d: Json, keys: readonly string[]) => Object.fromEntries(keys.map((k) => [k, d[k]]));

const REWIND_KEYS = ["as_of", "business", "checked", "clean", "totals", "headline", "top", "findings", "catches"] as const;
const WORK_KEYS = ["jobs_total", "judged", "done", "as_of", "drafts", "first_helper", "last_correction", "ladders", "lessons"] as const;
const GROW_KEYS = ["helpers", "scores", "proposals", "splits", "ladders"] as const;
const BUSINESS_KEYS = ["name", "kind", "direction", "rows", "currency", "date_style", "agreed_rate", "skipped_count"] as const;

function session(sample: SampleId, owner: string, corrections: Json[] = [], splits: Json[] = []) {
  return { files: [], sample, answers: {}, corrections, splits, refused: [], promotions: [], owner };
}

function slimRewind(rw: Json): Json {
  const out = pick(rw, REWIND_KEYS);
  out.business = (out.business as Json[]).map((f) => pick(f, BUSINESS_KEYS));
  out.catches = (out.catches as Json[]).map(({ source, ...c }) => ({ ...c, file: source.file, line_no: source.line }));
  out.findings = (out.findings as Json[]).map(({ rows, ...f }) => ({ ...f, row_uids: (rows as Json[]).map((r) => r.uid) }));
  return out;
}

async function slimWork(s: Json, top: string[], findings: Json[], signal: AbortSignal): Promise<Json> {
  const out = pick(await call("/work", s, signal), WORK_KEYS);
  const drafts = out.drafts as Json[];
  const have = new Set(drafts.map((d) => d.finding_uid));
  const judged = new Set((s.corrections as Json[]).map((c) => c.job_id));
  // Same as the script: a top-3 finding whose draft is past the first 12 still gets its draft.
  for (const uid of top.filter((u) => !have.has(u))) {
    const f = findings.find((x) => x.uid === uid);
    const jobId = f?.next_step?.job_id;
    if (!jobId || judged.has(jobId)) continue;
    try {
      drafts.push(await call("/draft", { ...s, job_id: jobId }, signal));
    } catch {
      /* after a split the job id can move helpers; the finding still links to its rows */
    }
  }
  out.drafts = drafts.map(({ sources, ...d }) => ({ ...d, source_uids: ((sources ?? []) as Json[]).map((r) => r.uid) }));
  return out;
}

/** Rebuild a bundle live. `frozen` supplies only the scripted sample corrections (inputs, not results). */
export async function fetchLiveBundle(id: SampleId, frozen: SampleBundle): Promise<SampleBundle> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), TIMEOUT_MS);
  try {
    const { signal } = ctl;
    const [status, sample] = await Promise.all([call("/status", undefined, signal), call(`/samples/${id}`, undefined, signal)]);
    const meta = sample.meta as Json;
    const owner = String(meta.name);
    const corrections = frozen.session_corrections as unknown as Json[];
    const base = session(id, owner);
    const before = session(id, owner, corrections);
    const [rwRaw, dream, growBefore, inbox] = await Promise.all([
      call("/rewind", base, signal),
      call("/dream", base, signal),
      call("/grow", before, signal),
      call("/inbox", base, signal),
    ]);
    const rewind = slimRewind(rwRaw);
    const proposal = (growBefore.proposals as Json[])[0];
    const splits: Json[] = [];
    if (proposal) {
      const split = pick(proposal, ["key", "parent", "dim", "value", "name"]);
      if (proposal.kind) split.kind = proposal.kind;
      splits.push(split);
    }
    const after = session(id, owner, corrections, splits);
    const top = rewind.top as string[];
    const findings = rewind.findings as Json[];
    const [workBefore, workAfter, growAfter] = await Promise.all([
      slimWork(before, top, findings, signal),
      slimWork(after, top, findings, signal),
      call("/grow", after, signal),
    ]);
    return {
      status,
      meta,
      rewind,
      brief: dream.brief,
      dream_meta: pick(dream, ["seed", "runs"]),
      session_corrections: corrections,
      work_before_split: workBefore,
      work_after_split: workAfter,
      grow_before_split: pick(growBefore, GROW_KEYS),
      grow_after_split: pick(growAfter, GROW_KEYS),
      inbox_mode: inbox.mode,
    } as unknown as SampleBundle;
  } finally {
    clearTimeout(timer);
  }
}
