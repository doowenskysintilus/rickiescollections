"use client";

import { useRef, useState } from "react";

import { useT } from "#i18n";
import { SlidersIcon } from "@/components/ui/icons";

/** Filters stay open beside the results on large screens, and fold away below. */
export function FilterPanel({ count, children }: { count: number; children: React.ReactNode }) {
  const t = useT();
  // Stays open while the filters apply themselves: the submit button closes it.
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const close = () => {
    if (!open) return;
    setOpen(false);
    toggle.current?.focus(); // also scrolls back up, to the top of the results
  };

  return (
    <div>
      <button
        ref={toggle}
        type="button"
        className="btn btn-secondary w-full scroll-mt-20 lg:hidden"
        aria-expanded={open}
        aria-controls="filtres"
        onClick={() => setOpen(!open)}
      >
        <SlidersIcon />
        {open ? t("Masquer les filtres") : t("Filtrer")}
        {count > 0 && <span className="badge badge-promo">{count}</span>}
      </button>
      <div
        id="filtres"
        className={`${open ? "entree mt-3" : "hidden"} lg:mt-0 lg:block`}
        onSubmit={close}
      >
        {children}
      </div>
    </div>
  );
}
