// Logo B "Thread" (recommended; Minhaj's pick pending). Swap this file to change the mark everywhere.
export function Mark({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" role="img" aria-label="mycelium" className="mark">
      <path
        d="M3 21L6 21A3 3 0 0 0 9 18L9 18A3 3 0 0 0 6 15L6 15A3 3 0 0 1 3 12L3 6A3 3 0 0 1 6 3L6 3A3 3 0 0 1 9 6L9 6A3 3 0 0 0 12 9L12 9A3 3 0 0 0 15 6L15 6A3 3 0 0 1 18 3L18 3A3 3 0 0 1 21 6L21 12A3 3 0 0 1 18 15L18 15A3 3 0 0 0 15 18L15 18A3 3 0 0 0 18 21L21 21"
        fill="none"
        stroke="currentColor"
        strokeWidth={3.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="3" cy="21" r="3" fill="var(--color-accent)" />
    </svg>
  );
}
