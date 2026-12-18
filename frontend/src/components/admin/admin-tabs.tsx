"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

/** Tabs across the top on small screens, a column on the left from 1024 px; always in view. */
export function AdminTabs({ links }: { links: { href: string; label: string }[] }) {
  const path = usePathname();
  const list = useRef<HTMLUListElement>(null);

  // On narrow screens the tabs scroll sideways: bring the current one into view.
  useEffect(() => {
    const row = list.current;
    const current = row?.querySelector<HTMLElement>("[aria-current=page]");
    if (row && current && row.scrollWidth > row.clientWidth) {
      row.scrollLeft = current.offsetLeft - (row.clientWidth - current.offsetWidth) / 2;
    }
  }, [path]);

  return (
    <nav aria-label="Tableau de bord" className="admin-menu">
      <p className="mb-2 hidden px-3 text-sm font-semibold text-muted lg:block">Administration</p>
      <ul ref={list} className="relative flex gap-1 overflow-x-auto lg:flex-col lg:overflow-visible">
        {links.map((link) => (
          <li key={link.href}>
            <Link
              href={link.href}
              aria-current={path.startsWith(link.href) ? "page" : undefined}
              className="-mb-px block whitespace-nowrap border-b-2 border-transparent px-4 py-3 font-semibold text-muted transition-colors hover:text-ink aria-[current=page]:border-prune aria-[current=page]:text-prune lg:mb-0 lg:rounded-control lg:border-b-0 lg:px-3 lg:py-2.5 lg:aria-[current=page]:bg-prune-pale"
            >
              {link.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
