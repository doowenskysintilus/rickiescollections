// The three textures sold, drawn as hair strands. Values match the catalogue filter.
export const TEXTURES = [
  { value: "lisse", label: "Lisse", path: "M4 20H196" },
  {
    value: "ondulée",
    label: "Ondulée",
    path: "M4 20c12-16 28-16 40 0s28 16 40 0 28-16 40 0 28 16 40 0 22-14 32-4",
  },
  {
    value: "bouclée",
    label: "Bouclée",
    path: "M4 24c20 6 34-6 30-16s-22-4-14 10 32 12 46 2 6-30-6-22-6 26 14 24 34-8 28-18-22-6-14 8 32 14 46 4 6-28-6-20-6 24 14 22 30-6 54-10",
  },
] as const;

export function Strand({
  texture,
  className,
  draw = false,
  delay = 0,
}: {
  texture: string;
  className?: string;
  draw?: boolean;
  delay?: number;
}) {
  const strand = TEXTURES.find((t) => t.value === texture);
  if (!strand) return null;
  return (
    <svg
      viewBox="0 0 200 40"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      aria-hidden="true"
      className={className}
    >
      <path
        d={strand.path}
        pathLength={1}
        className={draw ? "meche-dessin" : undefined}
        style={draw ? { animationDelay: `${delay}ms` } : undefined}
      />
    </svg>
  );
}
