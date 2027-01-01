import { useEffect, useRef } from "react";
import { getSample } from "../../data/samples";
import type { CatchRow, ContractFinding, FileView } from "../../data/types";
import { count, KIND_LABEL } from "../../lib/format";
import { Link, useRoute } from "../../lib/router";
import { useStore } from "../../lib/store";
import { Badge, Button, Money } from "../../ui/ui";
import { SourceRows } from "../../ui/SourceRows";

/** Finding detail panel: "How do you know, and what do I do next?" Opens beside Past on desktop, full width on phone. */
export function FindingPanel({ finding, onClose }: { finding: ContractFinding; onClose: () => void }) {
  const { go } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const splitActive = useStore((s) => s.splitActive[s.sample]);
  const ref = useRef<HTMLElement>(null);

  const idx = getSample(sampleId);
  const work = splitActive ? idx.bundle.work_after_split : idx.bundle.work_before_split;
  const grow = splitActive ? idx.bundle.grow_after_split : idx.bundle.grow_before_split;

  const rows: CatchRow[] = finding.row_uids
    .map((uid) => idx.catchByUid.get(uid))
    .filter((r): r is CatchRow => Boolean(r));

  const draft = work.drafts.find((d) => d.uid === finding.next_step.decision_uid);
  const helper = grow.helpers.find((h) => h.kinds.includes(finding.kind) && (h.parent === finding.helper || h.name === finding.helper))
    ?? grow.helpers.find((h) => h.uid === finding.helper_uid);

  useEffect(() => {
    ref.current?.querySelector<HTMLElement>("h2")?.focus({ preventScroll: true });
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !(e.target as HTMLElement).closest("dialog")) onClose(); };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [finding.uid, onClose]);

  const isRecoverable = finding.kind === "unpaid_in" || finding.kind === "fee";

  return (
    <aside ref={ref} className="panel" aria-labelledby="panel-h">
      <div className="panel-top">
        <Link to="/past" className="panel-back">← Past</Link>
        <div className="panel-top-right">
          <Badge kind="REAL" title="Calculated directly from the source CSV rows below." />
          <button type="button" className="btn btn-quiet btn-sm" onClick={onClose} aria-label="Close finding">
            <span aria-hidden="true">✕</span>
          </button>
        </div>
      </div>

      <p className="panel-kicker">{KIND_LABEL[finding.kind]}</p>
      <h2 id="panel-h" className="panel-h" tabIndex={-1}>{finding.claim}</h2>
      <p className="panel-amt"><Money map={finding.money} found={isRecoverable} alwaysDecimals /></p>

      <dl className="panel-facts">
        <div>
          <dt>The sum</dt>
          <dd className="num">{finding.sum_text}</dd>
        </div>
        <div>
          <dt>Rows checked</dt>
          <dd className="num">
            {count(finding.count)} {finding.count === 1 ? "row" : "rows"}
            {finding.open_count > 0 ? ` (${count(finding.open_count)} still open)` : ""}
            {finding.days_max > 0 ? ` · up to ${count(finding.days_max)} days` : ""}
          </dd>
        </div>
        <div>
          <dt>Handled by</dt>
          <dd>
            {helper ? (
              <Link to={`/team/${helper.uid}`} className="textlink">{helper.name}</Link>
            ) : finding.helper}
          </dd>
        </div>
      </dl>

      <h3 className="panel-h3">
        <span>Source rows ({count(rows.length)})</span>
      </h3>
      <SourceRows rows={rows} caption={`Source rows behind: ${finding.claim}`} initialLimit={8} />

      <div className="panel-action">
        {draft ? (
          <>
            <Button variant="primary" size="lg" onClick={() => go(`/today/${draft.uid}`)}>
              Open draft in Today
            </Button>
            <p className="panel-note">
              Action: {finding.next_step.what}. Ready in Today — nothing sends until you approve.
            </p>
          </>
        ) : (
          <p className="panel-note">
            Already judged in this session, or queued behind higher-value items in{" "}
            <Link to="/today" className="textlink">Today</Link>.
          </p>
        )}
      </div>
    </aside>
  );
}

/** Generic proof panel opened when tapping ANY summary number (headline total, headline part, kind total, files checked, or single row). */
export function RowsProofPanel({ kicker, title, sumText, note, rows, files, highlightUid, onClose }: {
  kicker: string;
  title: string;
  sumText: string;
  note?: string;
  rows: CatchRow[];
  files?: FileView[];
  highlightUid?: string;
  onClose: () => void;
}) {
  const ref = useRef<HTMLElement>(null);

  useEffect(() => {
    ref.current?.querySelector<HTMLElement>("h2")?.focus({ preventScroll: true });
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !(e.target as HTMLElement).closest("dialog")) onClose(); };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [title, onClose]);

  return (
    <aside ref={ref} className="panel" aria-labelledby="proof-h">
      <div className="panel-top">
        <Link to="/past" className="panel-back">← Past</Link>
        <div className="panel-top-right">
          <Badge kind="REAL" title="Exact source rows summed into this number." />
          <button type="button" className="btn btn-quiet btn-sm" onClick={onClose} aria-label="Close rows proof">
            <span aria-hidden="true">✕</span>
          </button>
        </div>
      </div>

      <p className="panel-kicker">{kicker}</p>
      <h2 id="proof-h" className="panel-h" tabIndex={-1}>{title}</h2>

      <dl className="panel-facts">
        <div>
          <dt>The sum</dt>
          <dd className="num">{sumText}</dd>
        </div>
        {note && (
          <div>
            <dt>Note</dt>
            <dd>{note}</dd>
          </div>
        )}
      </dl>

      {files && files.length > 0 && (
        <>
          <h3 className="panel-h3"><span>Files read ({files.length})</span></h3>
          <table className="rows" style={{ marginBottom: "var(--s-4)" }}>
            <thead>
              <tr>
                <th scope="col">File</th>
                <th scope="col">Read as</th>
                <th scope="col" className="n">Rows</th>
              </tr>
            </thead>
            <tbody>
              {files.map((fv) => (
                <tr key={fv.name}>
                  <td className="ref-col"><span className="ref-code">{fv.name}</span></td>
                  <td>
                    {fv.kind}{fv.direction ? ` (${fv.direction})` : ""}
                    {fv.agreed_rate != null ? ` · agreed ${fv.agreed_rate}%` : ""}
                    {fv.skipped_count > 0 ? ` · ${fv.skipped_count} skipped` : ""}
                  </td>
                  <td className="n num">{count(fv.rows)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      <h3 className="panel-h3"><span>Source rows ({count(rows.length)})</span></h3>
      <SourceRows rows={rows} caption={`Rows behind: ${title}`} initialLimit={12} highlightUid={highlightUid} />
    </aside>
  );
}
