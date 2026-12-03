// The Modus mark, option B "Path": three nodes of a workflow joined by one
// line that sketches an m. The first two nodes are ink (currentColor, so
// the mark follows the theme); the last is brand blue, the step handed on.
//
// This is the only place the mark is drawn in the app. To try another mark,
// change MARK_PATH and MARK_NODES here and the files in docs/brand/ (the
// favicon in public/ is a copy of docs/brand/modus-mark.svg).

export const BRAND_BLUE = "#2e4fff";

const MARK_PATH = "M8 30 L20 12 L32 30";
const MARK_NODES: ReadonlyArray<{ cx: number; cy: number; accent?: boolean }> = [
  { cx: 8, cy: 30 },
  { cx: 20, cy: 12 },
  { cx: 32, cy: 30, accent: true },
];

export function LogoMark({ size = 22 }: { size?: number }) {
  // Small sizes get a slightly heavier stroke and node so the mark holds up.
  const small = size <= 20;
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true" className="logo-mark">
      <path
        d={MARK_PATH}
        fill="none"
        stroke="currentColor"
        strokeWidth={small ? 4 : 3.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {MARK_NODES.map((n) => (
        <circle key={n.cx} cx={n.cx} cy={n.cy} r={small ? 5.5 : 5} fill={n.accent ? BRAND_BLUE : "currentColor"} />
      ))}
    </svg>
  );
}

export default function Logo() {
  return (
    <span className="logo">
      <LogoMark />
      <span className="logo-word">modus</span>
    </span>
  );
}
