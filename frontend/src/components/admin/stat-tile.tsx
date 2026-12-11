import Link from "next/link";

import { CountUp } from "@/components/motion/count-up";

/** One real figure, linking to the matching filtered list. */
export function StatTile({
  label,
  value,
  href,
  current,
  tone = "text-ink",
  delay = 0,
}: {
  label: string;
  value: number;
  href: string;
  current: boolean;
  tone?: string;
  delay?: number;
}) {
  return (
    <Link
      href={href}
      aria-current={current ? "true" : undefined}
      style={{ animationDelay: `${delay}ms` }}
      className="entree card block p-4 transition-shadow hover:shadow-raised aria-[current=true]:ring-2 aria-[current=true]:ring-prune sm:p-5"
    >
      <span className="block text-sm font-semibold text-muted">{label}</span>
      <span className={`mt-1 block font-display text-3xl font-bold tabular-nums ${tone}`}>
        <CountUp value={value} />
      </span>
    </Link>
  );
}
