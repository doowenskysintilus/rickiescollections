import { HeaderBackdrop } from "@/components/layout/header-backdrop";
import { Words } from "@/components/motion/words";

/** Full-width band at the top of every page; the menu floats over it. */
export function PageHeader({
  title,
  count,
  children,
}: {
  title: string;
  count?: number;
  children?: React.ReactNode;
}) {
  return (
    <header className="bandeau">
      <HeaderBackdrop />
      <div className="container-page">
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
          <h1 className="titre-page min-w-0 break-words">
            <Words text={title} />
            {count !== undefined && (
              <span className="font-medium tabular-nums text-white/60"> ({count})</span>
            )}
          </h1>
        </div>
        {children && <div className="cascade mt-4 space-y-3">{children}</div>}
      </div>
    </header>
  );
}
