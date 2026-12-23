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

/** Distinct flat geometric character portrait (48x48 viewBox) for each helper role. */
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

      {kind === "accountant" && (
        /* Side-part hair, crisp rectangular spectacles, shirt collar + ruled account book */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          <path d="M16 35 L19 40 L22 35" stroke="var(--color-text-secondary)" />
          <circle cx="19" cy="23" r="7.5" fill="var(--color-panel)" />
          {/* Side-part hair cap */}
          <path d="M11.5 22 C12 15, 25 14, 26.5 21 C23 19, 17 19, 11.5 22 Z" fill="var(--color-text)" stroke="none" />
          {/* Rectangular spectacles */}
          <rect x="13" y="21.5" width="5.2" height="3.8" rx="1" fill="var(--color-raised)" stroke="var(--color-accent)" />
          <rect x="19.8" y="21.5" width="5.2" height="3.8" rx="1" fill="var(--color-raised)" stroke="var(--color-accent)" />
          <line x1="18.2" y1="23.4" x2="19.8" y2="23.4" stroke="var(--color-accent)" />
          {/* Account book prop */}
          <rect x="30" y="26" width="11" height="15" rx="1.5" fill="var(--color-panel)" stroke="var(--color-accent)" />
          <line x1="33" y1="26" x2="33" y2="41" stroke="var(--color-border-strong)" />
          <line x1="35" y1="30.5" x2="38.5" y2="30.5" stroke="var(--color-accent)" />
          <line x1="35" y1="34" x2="38.5" y2="34" stroke="var(--color-text-secondary)" />
          <line x1="35" y1="37.5" x2="38.5" y2="37.5" stroke="var(--color-text-secondary)" />
        </g>
      )}

      {kind === "kitchen" && (
        /* Tall pleated chef toque, double-breasted coat silhouette, ladle/steam */
        <g stroke="var(--color-text)" {...S}>
          <path d="M11 43 C11 33, 33 33, 33 43" fill="var(--color-panel)" />
          <line x1="20" y1="34.5" x2="20" y2="43" stroke="var(--color-wait)" />
          <circle cx="23.5" cy="38" r="0.9" fill="var(--color-wait)" stroke="none" />
          <circle cx="23.5" cy="41" r="0.9" fill="var(--color-wait)" stroke="none" />
          {/* Head */}
          <rect x="15.5" y="18.5" width="13" height="13.5" rx="6.5" fill="var(--color-panel)" />
          {/* Tall pleated toque */}
          <path
            d="M15 20 V14 C13 11, 16.5 8, 19.5 10 C20.5 7, 23.5 7, 24.5 10 C27.5 8, 31 11, 29 14 V20 Z"
            fill="var(--color-panel)"
            stroke="var(--color-wait)"
          />
          <line x1="15.5" y1="18.5" x2="28.5" y2="18.5" stroke="var(--color-wait)" />
          {/* Steam curl */}
          <path d="M36 22 Q39 19 36 16" stroke="var(--color-wait)" />
          <path d="M40 24 Q42 22 40 20" stroke="var(--color-text-secondary)" />
        </g>
      )}

      {kind === "bargainer" && (
        /* Flat-cap market buyer in profile-tilt with crisp balance scale */
        <g stroke="var(--color-text)" {...S}>
          <path d="M10 43 C10 34, 30 34, 30 43" fill="var(--color-panel)" />
          {/* Scarf collar */}
          <path d="M15 35 Q20 39 25 35" stroke="var(--color-memory)" />
          <circle cx="20" cy="24" r="7.5" fill="var(--color-panel)" />
          {/* Flat market cap */}
          <path d="M12 21 C12.5 16, 25.5 15, 28 20 L30 21 H12 Z" fill="var(--color-panel)" stroke="var(--color-memory)" />
          {/* Neat mustache silhouette */}
          <path d="M17.5 27 Q20 26 22.5 27" stroke="var(--color-text-secondary)" />
          {/* Balance scale prop on right */}
          <line x1="36" y1="13" x2="36" y2="31" stroke="var(--color-memory)" />
          <line x1="30" y1="16" x2="42" y2="16" stroke="var(--color-memory)" />
          <path d="M29 21 L31 16 L33 21 Z" stroke="var(--color-memory)" />
          <path d="M39 21 L41 16 L43 21 Z" stroke="var(--color-memory)" />
        </g>
      )}

      {kind === "detective" && (
        /* Angled brimmed hat + upturned collar + raised magnifying glass */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 30 34, 30 43" fill="var(--color-panel)" />
          {/* Upturned trench collar */}
          <path d="M13 35 L16 32 L19.5 36 L23 32 L26 35" fill="var(--color-panel)" stroke="var(--color-text-secondary)" />
          {/* Head tucked under brim */}
          <circle cx="19.5" cy="24.5" r="7" fill="var(--color-panel)" />
          {/* Detective fedora brim */}
          <path d="M11.5 21 L14 14 L25 14 L27.5 21" fill="var(--color-panel)" stroke="var(--color-memory)" />
          <line x1="9.5" y1="21" x2="29.5" y2="21" stroke="var(--color-memory)" />
          {/* Magnifying glass held on right */}
          <circle cx="35.5" cy="24.5" r="5" fill="var(--color-raised)" stroke="var(--color-memory)" />
          <line x1="39" y1="28.5" x2="42.5" y2="33" stroke="var(--color-memory)" />
        </g>
      )}

      {kind === "credit" && (
        /* High hair bun, half-moon glasses, stitched notebook with bookmark */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          {/* Hair bun on crown */}
          <circle cx="19" cy="12" r="3.5" fill="var(--color-text)" stroke="none" />
          {/* Head + draped hair */}
          <path d="M12 22 C12 15.5, 26 15.5, 26 22 V26 C26 30, 12 30, 12 26 Z" fill="var(--color-panel)" />
          <path d="M12 21 Q19 17 26 21" stroke="var(--color-text)" />
          {/* Half-moon glasses */}
          <path d="M14 23.5 H18.2 A2.1 2.1 0 0 1 14 23.5 Z" stroke="var(--color-wait)" />
          <path d="M19.8 23.5 H24 A2.1 2.1 0 0 1 19.8 23.5 Z" stroke="var(--color-wait)" />
          {/* Stitched notebook */}
          <rect x="31" y="25" width="10" height="15" rx="1.5" fill="var(--color-panel)" stroke="var(--color-wait)" />
          <path d="M37 25 V31 L38.5 29.5 L40 31 V25" stroke="var(--color-wait)" />
          <line x1="33.5" y1="35" x2="38.5" y2="35" stroke="var(--color-text-secondary)" />
        </g>
      )}

      {kind === "tax" && (
        /* Clean bob silhouette, blazer lapels, folded stamped tax form */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          <path d="M14 35 L19 42 L24 35" stroke="var(--color-accent)" />
          {/* Bob hair silhouette */}
          <path d="M11 28 V21 C11 14, 27 14, 27 21 V28" fill="var(--color-panel)" />
          <circle cx="19" cy="23" r="6.5" fill="var(--color-panel)" />
          <path d="M13 20 Q19 16 25 20" stroke="var(--color-text)" />
          {/* Folded tax document with seal */}
          <path d="M31 24 H38 L41 27 V40 H31 Z" fill="var(--color-panel)" stroke="var(--color-accent)" />
          <path d="M38 24 V27 H41" stroke="var(--color-accent)" />
          <line x1="33.5" y1="31" x2="38.5" y2="31" stroke="var(--color-text-secondary)" />
          <circle cx="36" cy="36" r="2" fill="var(--color-accent)" stroke="none" />
        </g>
      )}

      {kind === "pricing" && (
        /* Three distinct geometric silhouettes gathered around a round table */
        <g stroke="var(--color-text)" {...S}>
          <circle cx="24" cy="13.5" r="3.8" fill="var(--color-panel)" />
          <path d="M18.5 21.5 C18.5 18, 29.5 18, 29.5 21.5" />
          <circle cx="12" cy="22.5" r="3.2" fill="var(--color-panel)" />
          <circle cx="36" cy="22.5" r="3.2" fill="var(--color-panel)" />
          <ellipse cx="24" cy="34" rx="13" ry="5.5" fill="var(--color-panel)" stroke="var(--color-wait)" />
          <line x1="19" y1="34" x2="29" y2="34" stroke="var(--color-text-secondary)" />
          <circle cx="24" cy="25" r="2" fill="var(--color-wait)" stroke="none" />
        </g>
      )}

      {kind === "meat" && (
        /* Tied kitchen bandana, sturdy butcher apron straps, hanging weight tag */
        <g stroke="var(--color-text)" {...S}>
          <path d="M10 43 C10 34, 30 34, 30 43" fill="var(--color-panel)" />
          {/* Butcher apron bib + straps */}
          <rect x="14.5" y="36" width="11" height="7" fill="var(--color-raised)" stroke="var(--color-memory)" />
          <line x1="16" y1="34" x2="16" y2="36" stroke="var(--color-memory)" />
          <line x1="24" y1="34" x2="24" y2="36" stroke="var(--color-memory)" />
          {/* Head + bandana wrap */}
          <circle cx="20" cy="23.5" r="7.5" fill="var(--color-panel)" />
          <path d="M12.8 20.5 C15 16, 25 16, 27.2 20.5 Z" fill="var(--color-memory)" stroke="var(--color-memory)" />
          <path d="M27 19 L30.5 17.5 M27 20.5 L30.5 22" stroke="var(--color-memory)" />
          {/* Weight prop */}
          <path d="M33 30 H41 L42 40 H32 Z" fill="var(--color-panel)" stroke="var(--color-memory)" />
          <path d="M35 30 A2 2 0 0 1 39 30" stroke="var(--color-memory)" />
        </g>
      )}

      {kind === "staples" && (
        /* Waved hair silhouette, wide market apron, grain sprig */
        <g stroke="var(--color-text)" {...S}>
          <path d="M10 43 C10 34, 30 34, 30 43" fill="var(--color-panel)" />
          <path d="M14 35 H26 V43 H14 Z" fill="var(--color-raised)" stroke="var(--color-accent)" />
          {/* Waved hair + head */}
          <path d="M12 28 C10 22, 13 14.5, 20 14.5 C27 14.5, 30 22, 28 28" fill="var(--color-panel)" />
          <circle cx="20" cy="23.5" r="6.5" fill="var(--color-panel)" />
          <path d="M14 21 Q17 18.5 20 20.5 Q23 18.5 26 21" stroke="var(--color-text)" />
          {/* Grain sprig prop */}
          <line x1="36" y1="40" x2="36" y2="17" stroke="var(--color-accent)" />
          <path d="M36 23 C33 21, 33 18, 36 17 C39 18, 39 21, 36 23 Z" fill="var(--color-panel)" stroke="var(--color-accent)" />
          <path d="M36 29 C32.5 27.5, 32.5 25, 36 24" stroke="var(--color-accent)" />
          <path d="M36 29 C39.5 27.5, 39.5 25, 36 24" stroke="var(--color-accent)" />
        </g>
      )}

      {kind === "manager" && (
        /* Short cropped hair, neat headset + mic, collared jacket with routing badge */
        <g stroke="var(--color-text)" {...S}>
          <path d="M11 43 C11 33.5, 37 33.5, 37 43" fill="var(--color-panel)" />
          <path d="M19 34.5 L24 39.5 L29 34.5" stroke="var(--color-accent)" />
          {/* Head */}
          <circle cx="24" cy="23.5" r="7.5" fill="var(--color-panel)" />
          {/* Short cropped hair */}
          <path d="M17 20 C17.5 15.5, 30.5 15.5, 31 20 C27 18.5, 21 18.5, 17 20 Z" fill="var(--color-text)" stroke="none" />
          {/* Headset band & mic */}
          <path d="M15.5 23 A8.5 8.5 0 0 1 32.5 23" stroke="var(--color-accent)" />
          <rect x="13.5" y="21.5" width="2.5" height="4.5" rx="1" fill="var(--color-accent)" stroke="none" />
          <path d="M15 26 Q18 28.5 22 27.5" stroke="var(--color-accent)" />
          <circle cx="22.5" cy="27.5" r="1.2" fill="var(--color-accent)" stroke="none" />
        </g>
      )}

      {kind === "helper" && (
        <g stroke="var(--color-text)" {...S}>
          <path d="M12 43 C12 34, 36 34, 36 43" fill="var(--color-panel)" />
          <circle cx="24" cy="23" r="7.5" fill="var(--color-panel)" />
          <circle cx="36" cy="13" r="2.5" fill="var(--color-accent)" stroke="none" />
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

      {/* Center-right: Owner seen from behind in crafted silhouette at the counter under a late-night lamp */}
      <g stroke="var(--color-text)" {...S}>
        {/* Countertop & wooden front */}
        <rect x="172" y="108" width="90" height="30" rx="2" fill="var(--color-panel)" />
        <line x1="172" y1="115" x2="262" y2="115" stroke="var(--color-border-strong)" />

        {/* Stacked bill books on left edge of counter */}
        <rect x="178" y="95" width="18" height="13" rx="1" fill="var(--color-raised)" stroke="var(--color-wait)" />
        <line x1="181" y1="99" x2="193" y2="99" stroke="var(--color-wait)" />
        <line x1="181" y1="103" x2="191" y2="103" stroke="var(--color-text-secondary)" />
        <rect x="180" y="90" width="14" height="5" rx="1" fill="var(--color-panel)" stroke="var(--color-text-secondary)" />

        {/* Open account book on counter */}
        <path d="M200 108 L204 101 H228 L232 108" fill="var(--color-raised)" stroke="var(--color-text-secondary)" />
        <line x1="216" y1="101" x2="216" y2="108" stroke="var(--color-border-strong)" />

        {/* Architect desk lamp on right of counter */}
        <line x1="252" y1="108" x2="255" y2="85" stroke="var(--color-wait)" />
        <line x1="255" y1="85" x2="243" y2="76" stroke="var(--color-wait)" />
        <path d="M236 79 L246 72 L248 82 Z" fill="var(--color-raised)" stroke="var(--color-wait)" />
        {/* Warm geometric lamp rays (1.5px dashes, no gradient) */}
        <line x1="238" y1="84" x2="233" y2="92" stroke="var(--color-wait)" strokeDasharray="2 3" />
        <line x1="243" y1="85" x2="242" y2="94" stroke="var(--color-wait)" strokeDasharray="2 3" />

        {/* Owner from behind (crafted seated back & tilted head silhouette) */}
        <path
          d="M202 108 C203 95, 209 89, 217 89 C226 89, 232 95, 234 108 Z"
          fill="var(--color-raised)"
          stroke="var(--color-text)"
        />
        {/* Back of neck & bowed head looking down at bills */}
        <path
          d="M210 89 C209 82, 212 75, 218.5 75 C225 75, 228 81, 226.5 89 Z"
          fill="var(--color-panel)"
          stroke="var(--color-text)"
        />
        {/* Hairline / crown contour from behind */}
        <path
          d="M211 84 C211 77, 226 77, 226.5 83.5 C223 81.5, 214 81.5, 211 84 Z"
          fill="var(--color-text)"
          stroke="none"
        />
        {/* Subtle shoulder crease */}
        <path d="M209 99 Q217 96 226 99" stroke="var(--color-border-strong)" />

        {/* Small teacup & steam wisp on counter */}
        <rect x="243" y="102" width="7" height="6" rx="1" fill="var(--color-panel)" stroke="var(--color-text-secondary)" />
        <path d="M246.5 99 Q248 97 246.5 95" stroke="var(--color-text-secondary)" />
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
