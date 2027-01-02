import { useState } from "react";
import type { CatchRow } from "../data/types";
import { count, shortDate } from "../lib/format";
import { Money } from "./ui";

/** The owner's own CSV rows — the exact proof behind every number on screen. */
export function SourceRows({ rows, caption, initialLimit = 10, highlightUid }: {
  rows: CatchRow[];
  caption: string;
  initialLimit?: number;
  highlightUid?: string;
}) {
  const [showAll, setShowAll] = useState(false);
  const visible = showAll || rows.length <= initialLimit ? rows : rows.slice(0, initialLimit);
  const hiddenCount = rows.length - visible.length;

  if (!rows.length) {
    return <p className="rows-empty">No source rows in this group.</p>;
  }

  return (
    <div className="rows-wrap">
      <table className="rows">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Ref</th>
            <th scope="col">Source row</th>
            <th scope="col" className="n">Amount</th>
          </tr>
        </thead>
        <tbody>
          {visible.map((r) => (
            <tr key={r.uid} className={highlightUid === r.uid ? "is-highlight" : undefined}>
              <td className="ref-col">
                <span className="ref-code">{r.ref}</span>
                <div className="src">{r.file}:{r.line_no}</div>
              </td>
              <td>
                <div className="row-line">{r.sum_text}</div>
                <div className="src">
                  {r.who}
                  {r.branch ? ` · ${r.branch}` : ""}
                  {r.promised ? ` · due ${shortDate(r.promised)}` : ""}
                  {r.still_open ? " · still open" : ""}
                </div>
              </td>
              <td className="n">
                {r.money != null ? <Money minor={r.money} currency={r.currency} alwaysDecimals /> : <span className="src">none</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {hiddenCount > 0 && (
        <div className="rows-more">
          <button type="button" className="textlink" onClick={() => setShowAll(true)}>
            Show all {count(rows.length)} rows ({count(hiddenCount)} more)
          </button>
        </div>
      )}
      {showAll && rows.length > initialLimit && (
        <div className="rows-more">
          <button type="button" className="textlink" onClick={() => setShowAll(false)}>
            Show fewer rows
          </button>
        </div>
      )}
    </div>
  );
}
