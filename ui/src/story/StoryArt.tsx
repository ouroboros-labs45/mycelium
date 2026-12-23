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
        /* Side-part hair, rectangular spectacles, shirt collar + ruled payout sheet */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          <path d="M16 35 L19 40 L22 35" stroke="var(--color-text-secondary)" />
          <circle cx="19" cy="23" r="7.5" fill="var(--color-panel)" />
          <path d="M11.5 22 C12 15, 25 14, 26.5 21 C23 19, 17 19, 11.5 22 Z" fill="var(--color-text)" stroke="none" />
          <rect x="13" y="21.5" width="5.2" height="3.8" rx="1" fill="var(--color-raised)" stroke="var(--color-accent)" />
          <rect x="19.8" y="21.5" width="5.2" height="3.8" rx="1" fill="var(--color-raised)" stroke="var(--color-accent)" />
          <line x1="18.2" y1="23.4" x2="19.8" y2="23.4" stroke="var(--color-accent)" />
          {/* Ruled payout book */}
          <rect x="30" y="26" width="11" height="15" rx="1.5" fill="var(--color-panel)" stroke="var(--color-accent)" />
          <line x1="33" y1="26" x2="33" y2="41" stroke="var(--color-border-strong)" />
          <line x1="35" y1="30.5" x2="38.5" y2="30.5" stroke="var(--color-accent)" />
          <line x1="35" y1="34" x2="38.5" y2="34" stroke="var(--color-text-secondary)" />
          <line x1="35" y1="37.5" x2="38.5" y2="37.5" stroke="var(--color-text-secondary)" />
        </g>
      )}

      {kind === "kitchen" && (
        /* Centered tall pleated chef toque + double-breasted chef coat (no stray marks) */
        <g stroke="var(--color-text)" {...S}>
          <path d="M12 43 C12 33, 36 33, 36 43" fill="var(--color-panel)" />
          <line x1="22" y1="34.5" x2="22" y2="43" stroke="var(--color-wait)" />
          <circle cx="25.5" cy="38" r="0.9" fill="var(--color-wait)" stroke="none" />
          <circle cx="25.5" cy="41" r="0.9" fill="var(--color-wait)" stroke="none" />
          {/* Head */}
          <rect x="17.5" y="19" width="13" height="13.5" rx="6.5" fill="var(--color-panel)" />
          {/* Tall pleated toque */}
          <path
            d="M17 20.5 V14.5 C15 11.5, 18.5 8.5, 21.5 10.5 C22.5 7.5, 25.5 7.5, 26.5 10.5 C29.5 8.5, 33 11.5, 31 14.5 V20.5 Z"
            fill="var(--color-panel)"
            stroke="var(--color-wait)"
          />
          <line x1="17.5" y1="19" x2="30.5" y2="19" stroke="var(--color-wait)" />
        </g>
      )}

      {kind === "bargainer" && (
        /* Market buyer wearing neat flat cap above forehead, holding balance scale */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          <path d="M14 35 Q19 39 24 35" stroke="var(--color-memory)" />
          <circle cx="19" cy="24.5" r="7" fill="var(--color-panel)" />
          {/* Flat market cap sitting above the forehead */}
          <path d="M12 20 C12.5 14.5, 24.5 14, 26.5 19 L29 20 H12 Z" fill="var(--color-panel)" stroke="var(--color-memory)" />
          {/* Balance scale prop on right */}
          <line x1="36" y1="14" x2="36" y2="33" stroke="var(--color-memory)" />
          <line x1="30" y1="17" x2="42" y2="17" stroke="var(--color-memory)" />
          <path d="M29 22 L31 17 L33 22 Z" stroke="var(--color-memory)" />
          <path d="M39 22 L41 17 L43 22 Z" stroke="var(--color-memory)" />
          <line x1="33" y1="33" x2="39" y2="33" stroke="var(--color-memory)" />
        </g>
      )}

      {kind === "detective" && (
        /* Brimmed hat + upturned collar + raised magnifying glass */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 30 34, 30 43" fill="var(--color-panel)" />
          <path d="M13 35 L16 32 L19.5 36 L23 32 L26 35" fill="var(--color-panel)" stroke="var(--color-text-secondary)" />
          <circle cx="19.5" cy="24.5" r="7" fill="var(--color-panel)" />
          <path d="M11.5 21 L14 14 L25 14 L27.5 21" fill="var(--color-panel)" stroke="var(--color-memory)" />
          <line x1="9.5" y1="21" x2="29.5" y2="21" stroke="var(--color-memory)" />
          <circle cx="35.5" cy="24.5" r="5" fill="var(--color-raised)" stroke="var(--color-memory)" />
          <line x1="39" y1="28.5" x2="42.5" y2="33" stroke="var(--color-memory)" />
        </g>
      )}

      {kind === "credit" && (
        /* High hair bun, clear round spectacles, stitched notebook with bookmark */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          <circle cx="19" cy="12" r="3.2" fill="var(--color-panel)" stroke="var(--color-text)" />
          <circle cx="19" cy="23.5" r="7" fill="var(--color-panel)" />
          <path d="M12.5 21 Q19 16.5 25.5 21" stroke="var(--color-text)" />
          {/* Clear round spectacles */}
          <circle cx="16.2" cy="24" r="2.2" fill="none" stroke="var(--color-wait)" />
          <circle cx="21.8" cy="24" r="2.2" fill="none" stroke="var(--color-wait)" />
          <line x1="18.4" y1="24" x2="19.6" y2="24" stroke="var(--color-wait)" />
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
          <path d="M11 28 V21 C11 14, 27 14, 27 21 V28" fill="var(--color-panel)" />
          <circle cx="19" cy="23" r="6.5" fill="var(--color-panel)" />
          <path d="M13 20 Q19 16 25 20" stroke="var(--color-text)" />
          <path d="M31 24 H38 L41 27 V40 H31 Z" fill="var(--color-panel)" stroke="var(--color-accent)" />
          <path d="M38 24 V27 H41" stroke="var(--color-accent)" />
          <line x1="33.5" y1="31" x2="38.5" y2="31" stroke="var(--color-text-secondary)" />
          <circle cx="36" cy="36" r="2" fill="var(--color-accent)" stroke="none" />
        </g>
      )}

      {kind === "pricing" && (
        /* Three silhouettes gathered around a committee table */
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
        /* Tied kitchen bandana, sturdy butcher apron straps, hanging weight */
        <g stroke="var(--color-text)" {...S}>
          <path d="M10 43 C10 34, 30 34, 30 43" fill="var(--color-panel)" />
          <rect x="14.5" y="36" width="11" height="7" fill="var(--color-raised)" stroke="var(--color-memory)" />
          <line x1="16" y1="34" x2="16" y2="36" stroke="var(--color-memory)" />
          <line x1="24" y1="34" x2="24" y2="36" stroke="var(--color-memory)" />
          <circle cx="20" cy="23.5" r="7.5" fill="var(--color-panel)" />
          <path d="M12.8 20.5 C15 16, 25 16, 27.2 20.5 Z" fill="var(--color-memory)" stroke="var(--color-memory)" />
          <path d="M27 19 L30.5 17.5 M27 20.5 L30.5 22" stroke="var(--color-memory)" />
          <path d="M33 30 H41 L42 40 H32 Z" fill="var(--color-panel)" stroke="var(--color-memory)" />
          <path d="M35 30 A2 2 0 0 1 39 30" stroke="var(--color-memory)" />
        </g>
      )}

      {kind === "staples" && (
        /* Waved hair silhouette, market apron, tied rice/spice sack */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          <path d="M13 35 H25 V43 H13 Z" fill="var(--color-raised)" stroke="var(--color-accent)" />
          <path d="M11 28 C9.5 22, 12.5 14.5, 19 14.5 C25.5 14.5, 28.5 22, 27 28" fill="var(--color-panel)" />
          <circle cx="19" cy="23.5" r="6.5" fill="var(--color-panel)" />
          <path d="M13 21 Q16 18.5 19 20.5 Q22 18.5 25 21" stroke="var(--color-text)" />
          {/* Tied rice / spice sack */}
          <path d="M33 22 L36 25 L39 22" stroke="var(--color-accent)" />
          <line x1="33.5" y1="25.5" x2="38.5" y2="25.5" stroke="var(--color-accent)" />
          <path d="M32.5 26 C30.5 30, 30.5 36, 32 40 H40 C41.5 36, 41.5 30, 39.5 26 Z" fill="var(--color-panel)" stroke="var(--color-accent)" />
          <line x1="34" y1="33" x2="38" y2="33" stroke="var(--color-text-secondary)" />
        </g>
      )}

      {kind === "manager" && (
        /* Collared jacket + clipboard with checklist (clear restaurant manager, not headset) */
        <g stroke="var(--color-text)" {...S}>
          <path d="M9 43 C9 34, 29 34, 29 43" fill="var(--color-panel)" />
          <path d="M15 35 L19 40 L23 35" stroke="var(--color-accent)" />
          <circle cx="19" cy="23.5" r="7" fill="var(--color-panel)" />
          <path d="M12.5 20 C13 15.5, 25 15.5, 25.5 20 C22 18.5, 16 18.5, 12.5 20 Z" fill="var(--color-text)" stroke="none" />
          {/* Clipboard prop */}
          <rect x="30" y="22" width="11" height="17" rx="1.5" fill="var(--color-panel)" stroke="var(--color-accent)" />
          <rect x="33" y="20" width="5" height="3" rx="0.8" fill="var(--color-raised)" stroke="var(--color-accent)" />
          <line x1="32.5" y1="28" x2="38.5" y2="28" stroke="var(--color-accent)" />
          <line x1="32.5" y1="32" x2="38.5" y2="32" stroke="var(--color-text-secondary)" />
          <line x1="32.5" y1="36" x2="36.5" y2="36" stroke="var(--color-text-secondary)" />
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

/** Single small restaurant shopfront with signboard, striped awning, and counter shutter. */
function Shopfront({ x, y, w = 28, h = 42 }: { x: number; y: number; w?: number; h?: number }) {
  const awningY = y + 10;
  const counterY = y + 18;
  return (
    <g stroke="var(--color-text)" {...S}>
      {/* Main shopfront wall */}
      <rect x={x} y={y} width={w} height={h} rx="1.5" fill="var(--color-raised)" />
      {/* Top signboard fascia */}
      <rect x={x - 1} y={y - 6} width={w + 2} height="8" rx="1" fill="var(--color-panel)" />
      <line x1={x + 5} y1={y - 2} x2={x + w - 5} y2={y - 2} stroke="var(--color-accent)" />
      {/* Slanted restaurant awning */}
      <path
        d={`M${x - 2} ${awningY + 6} L${x} ${awningY} H${x + w} L${x + w + 2} ${awningY + 6} Z`}
        fill="var(--color-panel)"
        stroke="var(--color-wait)"
      />
      <line x1={x + w * 0.33} y1={awningY} x2={x + w * 0.3} y2={awningY + 6} stroke="var(--color-wait)" />
      <line x1={x + w * 0.67} y1={awningY} x2={x + w * 0.7} y2={awningY + 6} stroke="var(--color-wait)" />
      {/* Serving counter window + half-open shutter slats */}
      <rect x={x + 4} y={counterY + 2} width={w - 8} height="11" rx="1" fill="var(--color-panel)" stroke="var(--color-text-secondary)" />
      <line x1={x + 5} y1={counterY + 5} x2={x + w - 5} y2={counterY + 5} stroke="var(--color-border-strong)" />
      <circle cx={x + w / 2} cy={counterY + 9} r="1.8" fill="var(--color-accent)" stroke="none" />
      {/* Lower shutter / shop door */}
      <rect x={x + 6} y={y + h - 10} width={w - 12} height="10" stroke="var(--color-text-secondary)" />
      <line x1={x + 6} y1={y + h - 6} x2={x + w - 6} y2={y + h - 6} stroke="var(--color-border-strong)" />
    </g>
  );
}

/** Tile 1: Restaurant shopfronts across 2 cities connected to one tired owner at a desk with bill books. */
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
      viewBox="0 0 380 168"
      className="st-art st-art-wide"
      role="img"
      aria-label="Illustration of restaurant shopfronts across two cities linked to one owner working at a desk piled with bill books"
    >
      {/* Street baseline */}
      <line x1="12" y1="142" x2="368" y2="142" stroke="var(--color-border-strong)" strokeWidth="1.5" />

      {/* Connecting threads from Hyderabad shopfronts to owner desk */}
      {Array.from({ length: leftShops }).map((_, idx) => {
        const cx = 32 + idx * 36;
        return (
          <path
            key={`lt-${idx}`}
            d={`M${cx} 90 Q${cx + 26} 44 218 60`}
            stroke="var(--color-text-faint)"
            strokeDasharray="3 3"
            {...S}
          />
        );
      })}

      {/* Left cluster: Hyderabad restaurant shopfronts */}
      {Array.from({ length: leftShops }).map((_, idx) => (
        <Shopfront key={`l-${idx}`} x={18 + idx * 36} y={100} w={28} h={42} />
      ))}

      {/* Center-right: Owner seated at an open-legged desk with stacked bill books & desk lamp */}
      <g stroke="var(--color-text)" {...S}>
        {/* Seated owner behind the desk (head & shoulders leaning over open bill book) */}
        <path
          d="M214 114 C215 100, 221 94, 229 94 C237 94, 243 100, 245 114"
          fill="var(--color-raised)"
          stroke="var(--color-text)"
        />
        <circle cx="229" cy="84" r="6.8" fill="var(--color-panel)" stroke="var(--color-text)" />
        {/* Hair cap */}
        <path
          d="M222.5 83 C223 76.5, 235 76.5, 235.5 83 C232.5 81, 225.5 81, 222.5 83 Z"
          fill="var(--color-text)"
          stroke="none"
        />

        {/* Desk tabletop & two crisp legs */}
        <rect x="176" y="114" width="102" height="5" rx="1" fill="var(--color-panel)" />
        <line x1="183" y1="119" x2="183" y2="142" stroke="var(--color-text-secondary)" />
        <line x1="271" y1="119" x2="271" y2="142" stroke="var(--color-text-secondary)" />
        {/* Under-desk drawer rail */}
        <rect x="183" y="119" width="28" height="9" fill="var(--color-raised)" stroke="var(--color-border-strong)" />
        <line x1="194" y1="123.5" x2="200" y2="123.5" stroke="var(--color-text-secondary)" />

        {/* Stack of 3 horizontal bill books on left edge of desk */}
        <rect x="181" y="108" width="24" height="6" rx="1" fill="var(--color-panel)" stroke="var(--color-wait)" />
        <line x1="184" y1="111" x2="202" y2="111" stroke="var(--color-border-strong)" />
        <rect x="183" y="102" width="22" height="6" rx="1" fill="var(--color-raised)" stroke="var(--color-text-secondary)" />
        <line x1="186" y1="105" x2="202" y2="105" stroke="var(--color-border-strong)" />
        <rect x="185" y="96" width="19" height="6" rx="1" fill="var(--color-panel)" stroke="var(--color-wait)" />
        {/* Small receipt slip sticking out of top bill book */}
        <path d="M198 96 V91 H203 V96" fill="var(--color-raised)" stroke="var(--color-wait)" />

        {/* Open bill book lying flat in front of owner */}
        <path d="M214 114 L218 107 H242 L246 114" fill="var(--color-raised)" stroke="var(--color-text)" />
        <line x1="230" y1="107" x2="230" y2="114" stroke="var(--color-border-strong)" />
        <line x1="220" y1="110.5" x2="227" y2="110.5" stroke="var(--color-text-secondary)" />
        <line x1="233" y1="110.5" x2="240" y2="110.5" stroke="var(--color-text-secondary)" />

        {/* Desk lamp on right corner shining onto the open bill book */}
        <line x1="262" y1="114" x2="272" y2="114" stroke="var(--color-wait)" />
        <path d="M267 114 L269 91 L256 82" stroke="var(--color-wait)" />
        <path d="M249 85 L259 78 L261 88 Z" fill="var(--color-raised)" stroke="var(--color-wait)" />
        <line x1="251" y1="90" x2="244" y2="101" stroke="var(--color-wait)" strokeDasharray="2 3" />
        <line x1="256" y1="91" x2="253" y2="103" stroke="var(--color-wait)" strokeDasharray="2 3" />
      </g>

      {/* Clear vertical dashed divider between Hyderabad and Dubai */}
      <line
        x1="296"
        y1="30"
        x2="296"
        y2="142"
        stroke="var(--color-text-secondary)"
        strokeWidth="1.5"
        strokeDasharray="4 4"
      />

      {/* Right cluster: Dubai shopfront + thread */}
      {Array.from({ length: Math.max(1, rightShops) }).map((_, idx) => {
        const sx = 316 + idx * 34;
        return (
          <g key={`r-${idx}`}>
            <path
              d={`M${sx + 16} 88 Q290 42 252 68`}
              stroke="var(--color-text-faint)"
              strokeDasharray="3 3"
              {...S}
            />
            <Shopfront x={sx} y={96} w={32} h={46} />
          </g>
        );
      })}

      {/* Sentence-case city captions below baseline */}
      <text x="86" y="158" textAnchor="middle" className="st-svg-lbl">
        Hyderabad
      </text>
      <text x="227" y="158" textAnchor="middle" className="st-svg-lbl">
        Owner&apos;s desk
      </text>
      <text x="332" y="158" textAnchor="middle" className="st-svg-lbl">
        Dubai
      </text>
    </svg>
  );
}

/** Tile 3: Printed kitchen order receipt beside a payout slip with the missing piece visibly cut off. */
export function ReceiptGapIllustration({
  shouldRatio = 1,
  paidRatio = 0.85,
}: {
  shouldRatio?: number;
  paidRatio?: number;
}) {
  const topY = 18;
  const fullH = Math.max(82, Math.round(104 * Math.min(1, Math.max(0.75, shouldRatio))));
  const fullBottom = topY + fullH;
  // Keep cut-off chunk clearly visible (24–32px tall) at the bottom of the payout slip
  const rawPaidH = Math.round(fullH * Math.min(0.82, Math.max(0.35, paidRatio)));
  const paidH = Math.min(fullH - 28, Math.max(46, rawPaidH));
  const tearY = topY + paidH;
  const cutGap = 6;
  const cutTop = tearY + cutGap;
  const cutBottom = fullBottom;

  return (
    <svg
      viewBox="0 0 320 154"
      className="st-art"
      role="img"
      aria-label="Illustration of a full printed kitchen receipt beside a delivery app payout slip with the missing bottom slice cut off"
    >
      {/* Left: Printed kitchen receipt (full height, serrated top & bottom edges) */}
      <g stroke="var(--color-text)" {...S}>
        <path
          d={`M42 ${topY} L48 ${topY + 4} L54 ${topY} L60 ${topY + 4} L66 ${topY} L72 ${topY + 4} L78 ${topY} L84 ${topY + 4} L90 ${topY} L96 ${topY + 4} L102 ${topY} L108 ${topY + 4} L114 ${topY} L120 ${topY + 4} L126 ${topY} V${fullBottom} L120 ${fullBottom - 4} L114 ${fullBottom} L108 ${fullBottom - 4} L102 ${fullBottom} L96 ${fullBottom - 4} L90 ${fullBottom} L84 ${fullBottom - 4} L78 ${fullBottom} L72 ${fullBottom - 4} L66 ${fullBottom} L60 ${fullBottom - 4} L54 ${fullBottom} L48 ${fullBottom - 4} L42 ${fullBottom} Z`}
          fill="var(--color-raised)"
        />
        {/* Receipt header bar */}
        <circle cx="53" cy={topY + 15} r="2.2" fill="var(--color-accent)" stroke="none" />
        <line x1="60" y1={topY + 15} x2="108" y2={topY + 15} stroke="var(--color-text)" />
        <line x1="50" y1={topY + 24} x2="118" y2={topY + 24} stroke="var(--color-border-strong)" strokeDasharray="2 2" />
        {/* Receipt line items + right-aligned price dashes */}
        <line x1="50" y1={topY + 35} x2="88" y2={topY + 35} stroke="var(--color-text-secondary)" />
        <line x1="100" y1={topY + 35} x2="118" y2={topY + 35} stroke="var(--color-text-secondary)" />
        <line x1="50" y1={topY + 47} x2="82" y2={topY + 47} stroke="var(--color-text-secondary)" />
        <line x1="100" y1={topY + 47} x2="118" y2={topY + 47} stroke="var(--color-text-secondary)" />
        <line x1="50" y1={topY + 59} x2="90" y2={topY + 59} stroke="var(--color-text-secondary)" />
        <line x1="100" y1={topY + 59} x2="118" y2={topY + 59} stroke="var(--color-text-secondary)" />
        {/* Receipt total divider + total line */}
        <line x1="50" y1={fullBottom - 26} x2="118" y2={fullBottom - 26} stroke="var(--color-border-strong)" />
        <line x1="50" y1={fullBottom - 14} x2="78" y2={fullBottom - 14} stroke="var(--color-text)" />
        <line x1="94" y1={fullBottom - 14} x2="118" y2={fullBottom - 14} stroke="var(--color-accent)" />
      </g>

      {/* Subtle alignment guide along the full bottom */}
      <line
        x1="130"
        y1={fullBottom - 2}
        x2="162"
        y2={fullBottom - 2}
        stroke="var(--color-wait)"
        strokeDasharray="3 3"
        {...S}
      />

      {/* Right top: Delivery app payout slip, cleanly cut/torn short */}
      <g stroke="var(--color-text-secondary)" {...S}>
        <path
          d={`M166 ${topY} L172 ${topY + 4} L178 ${topY} L184 ${topY + 4} L190 ${topY} L196 ${topY + 4} L202 ${topY} L208 ${topY + 4} L214 ${topY} L220 ${topY + 4} L226 ${topY} L232 ${topY + 4} L238 ${topY} L244 ${topY + 4} L250 ${topY} V${tearY} L238 ${tearY - 4} L224 ${tearY + 2} L208 ${tearY - 4} L192 ${tearY + 2} L178 ${tearY - 3} L166 ${tearY} Z`}
          fill="var(--color-panel)"
        />
        <line x1="176" y1={topY + 15} x2="230" y2={topY + 15} stroke="var(--color-text-secondary)" />
        <line x1="174" y1={topY + 24} x2="242" y2={topY + 24} stroke="var(--color-border-strong)" strokeDasharray="2 2" />
        <line x1="174" y1={topY + 36} x2="210" y2={topY + 36} stroke="var(--color-border-strong)" />
        <line x1="224" y1={topY + 36} x2="242" y2={topY + 36} stroke="var(--color-border-strong)" />
        <line x1="174" y1={topY + 48} x2="206" y2={topY + 48} stroke="var(--color-border-strong)" />
        <line x1="224" y1={topY + 48} x2="242" y2={topY + 48} stroke="var(--color-border-strong)" />
      </g>

      {/* Right bottom: Cut-off missing piece outlined in amber dashed line */}
      <g {...S}>
        <path
          d={`M166 ${cutTop} L178 ${cutTop - 3} L192 ${cutTop + 2} L208 ${cutTop - 4} L224 ${cutTop + 2} L238 ${cutTop - 4} L250 ${cutTop} V${cutBottom} L244 ${cutBottom - 3} L238 ${cutBottom} L232 ${cutBottom - 3} L226 ${cutBottom} L220 ${cutBottom - 3} L214 ${cutBottom} L208 ${cutBottom - 3} L202 ${cutBottom} L196 ${cutBottom - 3} L190 ${cutBottom} L184 ${cutBottom - 3} L178 ${cutBottom} L172 ${cutBottom - 3} L166 ${cutBottom} Z`}
          fill="none"
          stroke="var(--color-wait)"
          strokeDasharray="4 3"
        />
        <text
          x="208"
          y={cutTop + (cutBottom - cutTop) / 2 + 4}
          textAnchor="middle"
          className="st-svg-wait-lbl"
        >
          Missing
        </text>
      </g>

      {/* Sentence-case labels */}
      <text x="84" y="144" textAnchor="middle" className="st-svg-lbl">
        Order receipt
      </text>
      <text x="208" y="144" textAnchor="middle" className="st-svg-lbl">
        App payout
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
        <path
          d="M12 52 Q90 6 168 52"
          fill="none"
          stroke="var(--color-memory)"
          strokeWidth="1.5"
          strokeDasharray="4 4"
        />
        <path
          d="M160 44 L168 52 L158 55"
          fill="none"
          stroke="var(--color-memory)"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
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
      <g stroke="var(--color-text)" {...S}>
        <rect x="14" y="28" width="70" height="58" rx="4" fill="var(--color-raised)" />
        <line x1="26" y1="42" x2="66" y2="42" stroke="var(--color-text)" />
        <line x1="26" y1="52" x2="72" y2="52" stroke="var(--color-text-secondary)" />
        <line x1="26" y1="60" x2="58" y2="60" stroke="var(--color-text-secondary)" />
        <circle cx="64" cy="72" r="8" fill="var(--color-panel)" stroke={dotColor} />
        <circle cx="64" cy="72" r="2.5" fill={dotColor} stroke="none" />
      </g>

      <g stroke="var(--color-text)" {...S}>
        <path d="M84 22 C84 14, 98 14, 98 22 L95 34 H87 Z" fill="var(--color-panel)" />
        <rect x="76" y="34" width="30" height="8" rx="2" fill="var(--color-raised)" stroke={dotColor} />
        <line x1="79" y1="45" x2="103" y2="45" stroke={dotColor} />
      </g>
    </svg>
  );
}

/** Stack of paper quote sheets (replaces hamburger-like bars on Tile 6). */
function QuoteStackIcon() {
  return (
    <svg
      width="34"
      height="40"
      viewBox="0 0 34 40"
      className="st-quote-stack"
      aria-hidden="true"
    >
      <g {...S}>
        {/* Back sheet */}
        <rect x="9" y="3" width="21" height="27" rx="2" fill="var(--color-panel)" stroke="var(--color-text-faint)" />
        {/* Middle sheet */}
        <rect x="5" y="7" width="21" height="27" rx="2" fill="var(--color-panel)" stroke="var(--color-text-secondary)" />
        {/* Front quote sheet with folded corner & price lines */}
        <path
          d="M2 12 H17 L22 17 V37 H2 Z"
          fill="var(--color-raised)"
          stroke="var(--color-wait)"
        />
        <path d="M17 12 V17 H22" stroke="var(--color-wait)" />
        <line x1="6" y1="21" x2="17" y2="21" stroke="var(--color-wait)" />
        <line x1="6" y1="26" x2="18" y2="26" stroke="var(--color-text-secondary)" />
        <line x1="6" y1="31" x2="14" y2="31" stroke="var(--color-text-secondary)" />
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
      {/* Top: overloaded single helper beside a stack of paper quotes */}
      <div className="st-split-parent">
        <QuoteStackIcon />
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

/** Tile 7: Padlock icon (1.5px geometric) for owner-only rules. */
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
