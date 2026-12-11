"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function AdminTabs({ links }: { links: { href: string; label: string }[] }) {
  const path = usePathname();
  return (
    <nav aria-label="Tableau de bord" className="mb-8 border-b border-line">
      <ul className="flex gap-1 overflow-x-auto">
        {links.map((link) => (
          <li key={link.href}>
            <Link
              href={link.href}
              aria-current={path.startsWith(link.href) ? "page" : undefined}
              className="-mb-px block whitespace-nowrap border-b-2 border-transparent px-4 py-3 font-semibold text-muted transition-colors aria-[current=page]:border-prune aria-[current=page]:text-prune"
            >
              {link.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
