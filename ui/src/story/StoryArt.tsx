import type { AvatarKind } from "./storyData";

/**
 * Hand-crafted flat geometric inline SVG illustrations in the Underground palette.
 * Every stroke is 1.5px, flat, geometric, zero gradients, zero glows, zero emoji.
 */

const S = {
  strokeWidth: 1.5,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  fill: "none",
};

/** Friendly geometric character portrait (48x48 viewBox) for each helper role. */
export function WorkerAvatar({ kind, size = 48 }: { kind: AvatarKind; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      className="st-avatar"
      aria-hidden="true"
    >
      {/* Subtle geometric frame */}
      <rect
        x="1.5"
        y="1.5"
        width="45"
        height="45"
        rx="7"
        fill="var(--color-raised)"
        stroke="var(--color-border-strong)"
        strokeWidth="1.5"
      />

      {kind === "pricing" ? (
        /* Three small heads around a round table */
        <g stroke="var(--color-text)" {...S}>
          <circle cx="24" cy="14" r="4" />
          <circle cx="13" cy="24" r="3.5" />
          <circle cx="35" cy="24" r="3.5" />
          <ellipse cx="24" cy="34" rx="12" ry="5" stroke="var(--color-wait)" />
          <line x1="20" y1="34" x2="28" y2="34" stroke="var(--color-text-secondary)" />
          <circle cx="24" cy="24" r="2" fill="var(--color-wait)" stroke="none" />
        </g>
      ) : (
        <g stroke="var(--color-text)" {...S}>
          {/* Shoulders */}
          <path d="M12 42 C12 34, 36 34, 36 42" />
          {/* Head */}
          <circle cx="24" cy="23" r="8.5" fill="var(--color-panel)" />
          {/* Eyes & gentle smile */}
          <circle cx="21" cy="22.5" r="1" fill="var(--color-text)" stroke="none" />
          <circle cx="27" cy="22.5" r="1" fill="var(--color-text)" stroke="none" />
          <path d="M21.5 26.2 Q24 28.2 26.5 26.2" />

          {/* Role-specific geometric headwear / prop */}
          {kind === "accountant" && (
            <>
              <circle cx="20.5" cy="22.5" r="3" stroke="var(--color-accent)" />
              <circle cx="27.5" cy="22.5" r="3" stroke="var(--color-accent)" />
              <line x1="23.5" y1="22.5" x2="24.5" y2="22.5" stroke="var(--color-accent)" />
              <rect x="33" y="33" width="7" height="8" rx="1.5" fill="var(--color-panel)" stroke="var(--color-accent)" />
              <line x1="35" y1="36" x2="38" y2="36" stroke="var(--color-accent)" />
              <line x1="35" y1="38.5" x2="38" y2="38.5" stroke="var(--color-text-secondary)" />
            </>
          )}

          {kind === "kitchen" && (
            <>
              {/* Chef hat */}
              <path
                d="M17 16 L17 13 C17 10, 20.5 9.5, 22 11 C23 8.5, 25 8.5, 26 11 C27.5 9.5, 31 10, 31 13 L31 16 Z"
                fill="var(--color-panel)"
                stroke="var(--color-wait)"
              />
              {/* Steam curl */}
              <path d="M36 16 Q38 14 36 12" stroke="var(--color-wait)" />
            </>
          )}

          {kind === "bargainer" && (
            <>
              {/* Balance scale accent cleanly above head */}
              <line x1="15" y1="9.5" x2="33" y2="9.5" stroke="var(--color-memory)" />
              <line x1="24" y1="6.5" x2="24" y2="12.5" stroke="var(--color-memory)" />
              <path d="M13 12.5 L15 9.5 L17 12.5 Z" stroke="var(--color-memory)" />
              <path d="M31 12.5 L33 9.5 L35 12.5 Z" stroke="var(--color-memory)" />
            </>
          )}

          {kind === "meat" && (
            <>
              {/* Specialist collar & butcher weight tag */}
              <path d="M18 35 L24 40 L30 35" stroke="var(--color-memory)" />
              <rect x="33" y="10" width="8" height="8" rx="2" fill="var(--color-panel)" stroke="var(--color-memory)" />
              <path d="M35 14 L39 14 M37 12 L37 16" stroke="var(--color-memory)" />
            </>
          )}

          {kind === "staples" && (
            <>
              {/* Grain & leaf mark */}
              <path d="M18 35 L24 40 L30 35" stroke="var(--color-accent)" />
              <path d="M36 18 C36 12, 41 11, 41 11 C41 11, 41 17, 36 18 Z" fill="var(--color-panel)" stroke="var(--color-accent)" />
              <line x1="36" y1="18" x2="34" y2="20" stroke="var(--color-accent)" />
            </>
          )}

          {kind === "detective" && (
            <>
              {/* Brim cap */}
              <path d="M15 16.5 Q24 11 33 16.5" fill="var(--color-panel)" stroke="var(--color-memory)" />
              <line x1="13" y1="16.5" x2="36" y2="16.5" stroke="var(--color-memory)" />
              {/* Magnifier */}
              <circle cx="36" cy="34" r="3.5" fill="var(--color-panel)" stroke="var(--color-memory)" />
              <line x1="38.5" y1="36.5" x2="41.5" y2="39.5" stroke="var(--color-memory)" />
            </>
          )}

          {kind === "credit" && (
            <>
              {/* Notebook & bookmark */}
              <rect x="33" y="31" width="8" height="10" rx="1.5" fill="var(--color-panel)" stroke="var(--color-wait)" />
              <line x1="35.5" y1="34.5" x2="38.5" y2="34.5" stroke="var(--color-wait)" />
              <line x1="35.5" y1="37.5" x2="38.5" y2="37.5" stroke="var(--color-text-secondary)" />
              <circle cx="24" cy="11" r="2" fill="var(--color-wait)" stroke="none" />
            </>
          )}

          {kind === "tax" && (
            <>
              {/* Neat folded document badge */}
              <path d="M33 32 H39 L41 34 V41 H33 Z" fill="var(--color-panel)" stroke="var(--color-accent)" />
              <line x1="35" y1="36.5" x2="39" y2="36.5" stroke="var(--color-accent)" />
              <path d="M16 14 L24 10 L32 14" stroke="var(--color-accent)" />
            </>
          )}

          {kind === "manager" && (
            <>
              {/* Routing compass pin */}
              <circle cx="24" cy="11" r="2.2" fill="var(--color-accent)" stroke="none" />
              <path d="M16 14 L24 11 L32 14" stroke="var(--color-text-secondary)" />
              <path d="M21 35 L24 39 L27 35" stroke="var(--color-accent)" />
            </>
          )}

          {kind === "helper" && (
            <circle cx="36" cy="13" r="2.5" fill="var(--color-accent)" stroke="none" />
          )}
        </g>
      )}
    </svg>
  );
}

/** Tile 1: 5 outlets across 2 cities connected to one tired owner at a late-night desk. */
export function ShopIllustration({
  hydCount,
  otherCount,
}: {
  hydCount: number;
  otherCount: number;
}) {
  const leftShops = Math.max(1, Math.min(hydCount, 4));
  const rightShops = Math.max(0, Math.min(otherCount, 2));

  return (
    <svg
      viewBox="0 0 360 162"
      className="st-art st-art-wide"
      role="img"
      aria-label="Illustration of a tired shop owner at a desk linked to outlets across two cities"
    >
      {/* Horizon line */}
      <line x1="16" y1="138" x2="344" y2="138" stroke="var(--color-border-strong)" strokeWidth="1.5" />

      {/* Left cluster: City 1 kitchens */}
      {Array.from({ length: leftShops }).map((_, idx) => {
        const x = 22 + idx * 36;
        const y = 98;
        return (
          <g key={`l-${idx}`} stroke="var(--color-text)" {...S}>
            <rect x={x} y={y} width="26" height="40" rx="2" fill="var(--color-raised)" />
            {/* Awning roof */}
            <path d={`M${x - 2} ${y} L${x + 13} ${y - 9} L${x + 28} ${y} Z`} fill="var(--color-panel)" />
            {/* Kitchen window */}
            <rect x={x + 6} y={y + 8} width="14" height="10" rx="1" stroke="var(--color-text-secondary)" />
            {/* Door */}
            <rect x={x + 9} y={y + 24} width="8" height="14" stroke="var(--color-text-secondary)" />
            {/* Live kitchen dot */}
            <circle cx={x + 13} cy={y + 13} r="2" fill="var(--color-accent)" stroke="none" />
            {/* Connecting thread toward owner desk */}
            <path
              d={`M${x + 13} ${y - 12} Q${x + 28} 48 188 54`}
              stroke="var(--color-border-strong)"
              strokeDasharray="3 3"
            />
          </g>
        );
      })}

      {/* Center-right: Tired owner at desk with lamp & receipt stacks */}
      <g stroke="var(--color-text)" {...S}>
        {/* Desk */}
        <rect x="176" y="106" width="84" height="32" rx="2" fill="var(--color-panel)" />
        {/* Receipt stacks */}
        <rect x="184" y="92" width="16" height="14" rx="1" fill="var(--color-raised)" stroke="var(--color-wait)" />
        <line x1="187" y1="96" x2="197" y2="96" stroke="var(--color-wait)" />
        <line x1="187" y1="100" x2="195" y2="100" stroke="var(--color-text-secondary)" />
        <rect x="203" y="97" width="14" height="9" rx="1" fill="var(--color-raised)" stroke="var(--color-text-secondary)" />

        {/* Owner sitting, resting chin on hand */}
        <circle cx="232" cy="76" r="9.5" fill="var(--color-panel)" />
        {/* Tired half-closed eyes */}
        <path d="M227.5 76 H230.5 M233.5 76 H236.5" />
        <path d="M230 80.5 Q232 79.5 234 80.5" stroke="var(--color-text-secondary)" />
        {/* Shoulders & elbow on desk */}
        <path d="M218 106 C218 93, 246 93, 246 106" />
        <path d="M224 106 L225 90 L228 84" />

        {/* Desk lamp */}
        <path d="M254 106 V86 L246 80" stroke="var(--color-wait)" />
        <path d="M242 82 L250 78 L249 85 Z" fill="var(--color-wait)" stroke="none" />
      </g>

      {/* Dashed sea / city divider */}
      <line x1="278" y1="36" x2="278" y2="138" stroke="var(--color-border-strong)" strokeWidth="1.5" strokeDasharray="4 4" />

      {/* Right cluster: City 2 kitchen(s) */}
      {Array.from({ length: Math.max(1, rightShops) }).map((_, idx) => {
        const x = 296 + idx * 32;
        const y = 92;
        return (
          <g key={`r-${idx}`} stroke="var(--color-text)" {...S}>
            <rect x={x} y={y} width="32" height="46" rx="2" fill="var(--color-raised)" />
            <path d={`M${x} ${y} L${x + 16} ${y - 10} L${x + 32} ${y} Z`} fill="var(--color-panel)" />
            <rect x={x + 8} y={y + 10} width="16" height="12" rx="1" stroke="var(--color-text-secondary)" />
            <rect x={x + 11} y={y + 28} width="10" height="18" stroke="var(--color-text-secondary)" />
            <circle cx={x + 16} cy={y + 16} r="2" fill="var(--color-accent)" stroke="none" />
            <path
              d={`M${x + 16} ${y - 14} Q276 42 248 64`}
              stroke="var(--color-border-strong)"
              strokeDasharray="3 3"
            />
          </g>
        );
      })}

      {/* City captions below baseline */}
      <text x="89" y="152" textAnchor="middle" className="st-svg-lbl">
        HYDERABAD
      </text>
      <text x="312" y="152" textAnchor="middle" className="st-svg-lbl">
        DUBAI
      </text>
    </svg>
  );
}

/** Tile 3: Two receipts side-by-side showing the payout gap caught by the Accountant. */
export function ReceiptGapIllustration({
  shouldRatio = 1,
  paidRatio = 0.85,
}: {
  shouldRatio?: number;
  paidRatio?: number;
}) {
  const maxBar = 96;
  const hShould = Math.max(40, Math.round(maxBar * Math.min(1, Math.max(0.4, shouldRatio))));
  const rawPaid = Math.round(maxBar * Math.min(1, Math.max(0.08, paidRatio)));
  // Ensure the missing slice is always visually legible (at least 20px) without overlapping the paid bar
  const hPaid = Math.max(16, Math.min(hShould - 22, rawPaid));
  const gapTop = 124 - hShould;
  const paidTop = 124 - hPaid;
  const gapBoxHeight = Math.max(16, paidTop - gapTop - 4);

  return (
    <svg
      viewBox="0 0 320 148"
      className="st-art"
      role="img"
      aria-label="Illustration comparing the expected payout against the shorter payout from the delivery app"
    >
      {/* Baseline */}
      <line x1="20" y1="124" x2="300" y2="124" stroke="var(--color-border-strong)" strokeWidth="1.5" />

      {/* Left column: Kitchen order slip (full height) */}
      <g stroke="var(--color-text)" {...S}>
        <rect
          x="52"
          y={gapTop}
          width="68"
          height={hShould}
          rx="4"
          fill="var(--color-raised)"
        />
        <line x1="64" y1={gapTop + 16} x2="108" y2={gapTop + 16} stroke="var(--color-text-secondary)" />
        <line x1="64" y1={gapTop + 26} x2="96" y2={gapTop + 26} stroke="var(--color-border-strong)" />
        <line x1="64" y1={gapTop + 36} x2="102" y2={gapTop + 36} stroke="var(--color-border-strong)" />
        <circle cx="86" cy={gapTop + 7} r="2.2" fill="var(--color-accent)" stroke="none" />
      </g>

      {/* Right column: Delivery app payout (shorter) + cleanly separated dashed missing slice */}
      <g {...S}>
        {/* Missing gap outline sitting above paid bar */}
        <rect
          x="166"
          y={gapTop}
          width="68"
          height={gapBoxHeight}
          rx="4"
          fill="none"
          stroke="var(--color-wait)"
          strokeDasharray="4 3"
        />
        {/* Paid body */}
        <rect
          x="166"
          y={paidTop}
          width="68"
          height={hPaid}
          rx="4"
          fill="var(--color-panel)"
          stroke="var(--color-text-secondary)"
        />
        <line x1="178" y1={paidTop + 14} x2="222" y2={paidTop + 14} stroke="var(--color-border-strong)" />
        <line x1="178" y1={paidTop + 24} x2="210" y2={paidTop + 24} stroke="var(--color-border-strong)" />
        {/* Comparison horizontal rule across top */}
        <line
          x1="124"
          y1={gapTop}
          x2="162"
          y2={gapTop}
          stroke="var(--color-wait)"
          strokeDasharray="3 3"
        />
        {/* Caliper bracket on the right pointing at the missing gap */}
        <path
          d={`M242 ${gapTop + 2} H250 V${gapTop + gapBoxHeight - 2} H242`}
          stroke="var(--color-wait)"
        />
        <circle cx="258" cy={gapTop + gapBoxHeight / 2} r="3" fill="var(--color-wait)" stroke="none" />
      </g>

      {/* Small geometric labels */}
      <text x="86" y="140" textAnchor="middle" className="st-svg-lbl">
        ORDER SLIP
      </text>
      <text x="200" y="140" textAnchor="middle" className="st-svg-lbl">
        APP PAYOUT
      </text>
    </svg>
  );
}

/** Tile 4: Two characters passing a shared note across a dashed memory arc. */
export function NotePassIllustration({
  authorAvatar,
  readerAvatar,
  authorLabel,
  readerLabel,
}: {
  authorAvatar: AvatarKind;
  readerAvatar: AvatarKind;
  authorLabel: string;
  readerLabel: string;
}) {
  return (
    <div className="st-notepass" aria-label={`${authorLabel} passes a note to ${readerLabel}`}>
      <div className="st-notepass-char">
        <WorkerAvatar kind={authorAvatar} size={56} />
        <span className="st-notepass-name">{authorLabel}</span>
      </div>

      <svg
        viewBox="0 0 180 76"
        className="st-notepass-arc"
        aria-hidden="true"
      >
        {/* Dashed arc */}
        <path
          d="M12 52 Q90 6 168 52"
          fill="none"
          stroke="var(--color-memory)"
          strokeWidth="1.5"
          strokeDasharray="4 4"
        />
        {/* Arrow head at reader end */}
        <path
          d="M160 44 L168 52 L158 55"
          fill="none"
          stroke="var(--color-memory)"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {/* Folded note slip riding along the arc */}
        <g transform="translate(74, 10)" className="st-note-float">
          <path
            d="M0 4 H24 L32 12 V34 H0 Z"
            fill="var(--color-panel)"
            stroke="var(--color-memory)"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />
          <path
            d="M24 4 V12 H32"
            fill="none"
            stroke="var(--color-memory)"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />
          <line x1="6" y1="17" x2="22" y2="17" stroke="var(--color-text)" strokeWidth="1.5" strokeLinecap="round" />
          <line x1="6" y1="23" x2="26" y2="23" stroke="var(--color-text-secondary)" strokeWidth="1.5" strokeLinecap="round" />
          <line x1="6" y1="28" x2="18" y2="28" stroke="var(--color-text-secondary)" strokeWidth="1.5" strokeLinecap="round" />
        </g>
      </svg>

      <div className="st-notepass-char">
        <WorkerAvatar kind={readerAvatar} size={56} />
        <span className="st-notepass-name">{readerLabel}</span>
      </div>
    </div>
  );
}

/** Tile 5: Owner's wooden stamp waiting over a draft letter. */
export function BossStampIllustration({ approved }: { approved: boolean }) {
  const dotColor = approved ? "var(--color-accent)" : "var(--color-wait)";
  return (
    <svg
      viewBox="0 0 120 96"
      className="st-art st-art-stamp"
      role="img"
      aria-label={approved ? "Approved letter with stamp" : "Draft letter waiting for owner approval"}
    >
      {/* Draft letter */}
      <g stroke="var(--color-text)" {...S}>
        <rect x="14" y="28" width="70" height="58" rx="4" fill="var(--color-raised)" />
        <line x1="26" y1="42" x2="66" y2="42" stroke="var(--color-text)" />
        <line x1="26" y1="52" x2="72" y2="52" stroke="var(--color-text-secondary)" />
        <line x1="26" y1="60" x2="58" y2="60" stroke="var(--color-text-secondary)" />
        {/* Seal circle */}
        <circle cx="64" cy="72" r="8" fill="var(--color-panel)" stroke={dotColor} />
        <circle cx="64" cy="72" r="2.5" fill={dotColor} stroke="none" />
      </g>

      {/* Geometric stamp hovering / resting */}
      <g stroke="var(--color-text)" {...S}>
        <path d="M84 22 C84 14, 98 14, 98 22 L95 34 H87 Z" fill="var(--color-panel)" />
        <rect x="76" y="34" width="30" height="8" rx="2" fill="var(--color-raised)" stroke={dotColor} />
        <line x1="79" y1="45" x2="103" y2="45" stroke={dotColor} />
      </g>
    </svg>
  );
}

/** Tile 6: Animated CSS/SVG growth — one overloaded Bargainer splitting into two calm specialists. */
export function TeamSplitIllustration({
  parentTitle,
  tasksPerWeek,
  leftTitle,
  leftCount,
  rightTitle,
  rightCount,
}: {
  parentTitle: string;
  tasksPerWeek: number | null;
  leftTitle: string;
  leftCount: number;
  rightTitle: string;
  rightCount: number;
}) {
  return (
    <div className="st-split-diagram" aria-label={`${parentTitle} splits into ${leftTitle} and ${rightTitle}`}>
      {/* Top: overloaded single helper */}
      <div className="st-split-parent">
        <div className="st-split-stack" aria-hidden="true">
          <span className="st-slip" />
          <span className="st-slip" />
          <span className="st-slip" />
        </div>
        <WorkerAvatar kind="bargainer" size={52} />
        <div className="st-split-meta">
          <span className="st-split-name">{parentTitle}</span>
          {tasksPerWeek != null && (
            <span className="st-split-count t-wait">{tasksPerWeek} quotes / week</span>
          )}
        </div>
      </div>

      {/* Middle: animated geometric dividing thread */}
      <svg viewBox="0 0 280 56" className="st-split-svg" aria-hidden="true">
        <path
          d="M140 2 V18 A12 12 0 0 1 128 30 H76 A12 12 0 0 0 64 42 V54"
          className="st-split-path st-split-left"
          fill="none"
          stroke="var(--color-memory)"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
        <path
          d="M140 2 V18 A12 12 0 0 0 152 30 H204 A12 12 0 0 1 216 42 V54"
          className="st-split-path st-split-right"
          fill="none"
          stroke="var(--color-memory)"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
        <circle cx="140" cy="24" r="3.5" fill="var(--color-memory)" className="st-split-node" />
        <circle cx="64" cy="52" r="3" fill="var(--color-accent)" />
        <circle cx="216" cy="52" r="3" fill="var(--color-accent)" />
      </svg>

      {/* Bottom: two focused specialists */}
      <div className="st-split-kids">
        <div className="st-split-kid">
          <WorkerAvatar kind="meat" size={48} />
          <span className="st-split-name">{leftTitle}</span>
          <span className="st-split-count t-accent">{leftCount} / week</span>
        </div>
        <div className="st-split-kid">
          <WorkerAvatar kind="staples" size={48} />
          <span className="st-split-name">{rightTitle}</span>
          <span className="st-split-count t-accent">{rightCount} / week</span>
        </div>
      </div>
    </div>
  );
}

/** Tile 7: Padlock icon (1.5px geometric) for owner-only doors. */
export function LockIllustration() {
  return (
    <svg
      width="32"
      height="32"
      viewBox="0 0 32 32"
      className="st-lock-svg"
      aria-hidden="true"
    >
      <g stroke="var(--color-redline)" {...S}>
        <path d="M11 14 V10 A5 5 0 0 1 21 10 V14" />
        <rect x="7" y="14" width="18" height="13" rx="3" fill="var(--color-raised)" />
        <circle cx="16" cy="20" r="1.8" fill="var(--color-redline)" stroke="none" />
        <line x1="16" y1="21.5" x2="16" y2="24" />
      </g>
    </svg>
  );
}
