/**
 * Answers given to the built-in example companies, kept for this tab.
 *
 * The public demo runs on several servers that share no storage, so the server that heard a yes may not be the
 * one that answers the next refresh. We keep the record exactly as that server returned it, and show it wherever
 * another server still says it is waiting. Other visitors are not affected. A company the owner set up does not
 * need this: its answers travel with every request (see encodeSpecHeader).
 */
type Answerable = { id: string; approval_status?: string; status?: string };
const KEY = "mycelium_answers_v1";
const waiting = (r: Answerable) => r.approval_status === "pending" || r.status === "proposed";

function kept(): Record<string, unknown> {
  try { return JSON.parse(sessionStorage.getItem(KEY) ?? "{}"); } catch { return {}; }
}

export function keepAnswer<T extends Answerable>(record: T): T {
  if (!waiting(record)) {
    try { sessionStorage.setItem(KEY, JSON.stringify({ ...kept(), [record.id]: record })); } catch { /* the server still has it */ }
  }
  return record;
}

export function withAnswers<T extends Answerable>(list: T[]): T[] {
  const mine = kept();
  return list.map((r) => (waiting(r) && mine[r.id] as T) || r);
}
