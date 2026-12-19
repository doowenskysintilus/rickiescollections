"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { ChevronIcon } from "@/components/ui/icons";

export interface AdminLink {
  href: string;
  label: string;
}
export interface AdminGroup {
  label: string;
  items: AdminLink[];
}

const TAB =
  "-mb-px flex w-full items-center gap-1.5 whitespace-nowrap border-b-2 border-transparent px-4 py-3 font-semibold text-muted transition-colors hover:text-ink lg:mb-0 lg:rounded-control lg:border-b-0 lg:px-3 lg:py-2.5";
const CURRENT_TAB = "border-prune text-prune lg:bg-prune-pale";
const SUB =
  "block whitespace-nowrap rounded-control px-3 py-2 text-sm font-semibold text-muted transition-colors hover:text-ink aria-[current=page]:bg-prune-pale aria-[current=page]:text-prune";

/** Tabs across the top on small screens, a column on the left from 1024 px; always in view.
 * A group (Articles, Statistiques) unfolds under its name on large screens, and as a second row
 * under the tabs on small ones. */
export function AdminTabs({ links }: { links: (AdminLink | AdminGroup)[] }) {
  const path = usePathname();
  const type = useSearchParams().get("type") ?? "";
  const list = useRef<HTMLUListElement>(null);
  const subRow = useRef<HTMLUListElement>(null);

  // A sub-link may carry ?type=...: it is current only on that category; "Tous" when none.
  const isCurrent = (href: string) => {
    const [base, query] = href.split("?");
    return path.startsWith(base) && (new URLSearchParams(query).get("type") ?? "") === type;
  };
  const groupOf = () =>
    links.find((l): l is AdminGroup => "items" in l && l.items.some((i) => isCurrent(i.href)))
      ?.label ?? null;
  const [open, setOpen] = useState<string | null>(groupOf);

  // Arriving on a page of a group opens that group.
  useEffect(() => {
    const current = groupOf();
    if (current) setOpen(current);
  }, [path, type]); // groupOf reads only these

  // On narrow screens the tabs and the group's row scroll sideways: bring the current one into view.
  useEffect(() => {
    for (const [row, selector] of [
      [list.current, "[data-current]"],
      [subRow.current, "[aria-current=page]"],
    ] as const) {
      const current = row?.querySelector<HTMLElement>(selector);
      if (row && current && row.scrollWidth > row.clientWidth) {
        row.scrollLeft = current.offsetLeft - (row.clientWidth - current.offsetWidth) / 2;
      }
    }
  }, [path, type]);

  const subLinks = (group: AdminGroup) =>
    group.items.map((item) => (
      <li key={item.href}>
        <Link
          href={item.href}
          aria-current={isCurrent(item.href) ? "page" : undefined}
          className={SUB}
        >
          {item.label}
        </Link>
      </li>
    ));
  const unfolded = links.find((l): l is AdminGroup => "items" in l && l.label === open);
  const id = (label: string, where: string) =>
    `menu-${where}-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;

  return (
    <nav aria-label="Tableau de bord" className="admin-menu">
      <p className="mb-2 hidden px-3 text-sm font-semibold text-muted lg:block">Administration</p>
      <ul ref={list} className="relative flex gap-1 overflow-x-auto lg:flex-col lg:overflow-visible">
        {links.map((link) => {
          if (!("items" in link)) {
            const current = isCurrent(link.href);
            return (
              <li key={link.href}>
                <Link
                  href={link.href}
                  aria-current={current ? "page" : undefined}
                  data-current={current || undefined}
                  className={`${TAB} ${current ? CURRENT_TAB : ""}`}
                >
                  {link.label}
                </Link>
              </li>
            );
          }
          const expanded = open === link.label;
          const holdsCurrent = link.items.some((i) => isCurrent(i.href));
          return (
            <li key={link.label}>
              <button
                type="button"
                aria-expanded={expanded}
                aria-controls={`${id(link.label, "side")} ${id(link.label, "row")}`}
                data-current={holdsCurrent || undefined}
                onClick={() => setOpen(expanded ? null : link.label)}
                className={`${TAB} ${holdsCurrent ? "border-prune text-prune" : ""}`}
              >
                {link.label}
                <ChevronIcon
                  className={`size-4 transition-transform duration-200 motion-reduce:transition-none ${expanded ? "rotate-90" : ""}`}
                />
              </button>
              {expanded && (
                <ul
                  id={id(link.label, "side")}
                  className="mb-1 ml-3 mt-0.5 hidden border-l border-line pl-2 lg:block"
                >
                  {subLinks(link)}
                </ul>
              )}
            </li>
          );
        })}
      </ul>
      {unfolded && (
        <ul
          ref={subRow}
          id={id(unfolded.label, "row")}
          aria-label={unfolded.label}
          className="relative flex gap-1 overflow-x-auto py-2 lg:hidden"
        >
          {subLinks(unfolded)}
        </ul>
      )}
    </nav>
  );
}
