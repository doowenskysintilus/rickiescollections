"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useState } from "react";

import { SlidersIcon } from "@/components/ui/icons";

/** Filters stay open beside the results on large screens, and fold away below. */
export function FilterPanel({ count, children }: { count: number; children: React.ReactNode }) {
  const location = `${usePathname()}?${useSearchParams()}`;
  // Open only for the URL it was opened on: applying a filter closes it.
  const [openedAt, setOpenedAt] = useState<string | null>(null);
  const open = openedAt === location;

  return (
    <div>
      <button
        type="button"
        className="btn btn-secondary w-full lg:hidden"
        aria-expanded={open}
        aria-controls="filtres"
        onClick={() => setOpenedAt(open ? null : location)}
      >
        <SlidersIcon />
        {open ? "Masquer les filtres" : "Filtrer"}
        {count > 0 && <span className="badge badge-promo">{count}</span>}
      </button>
      <div id="filtres" className={`${open ? "entree mt-3" : "hidden"} lg:mt-0 lg:block`}>
        {children}
      </div>
    </div>
  );
}
