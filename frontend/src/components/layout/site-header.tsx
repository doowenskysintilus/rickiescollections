import Link from "next/link";
import { Suspense } from "react";

import { DesktopNav, MobileNav, type NavLink } from "@/components/layout/main-nav";
import { ScrollFlag } from "@/components/layout/scroll-flag";
import { SearchDialog } from "@/components/layout/search-dialog";
import { BagIcon, UserIcon } from "@/components/ui/icons";

const SHOP_LINKS: NavLink[] = [
  { href: "/produits", label: "Boutique" },
  { href: "/mode", label: "Mode" },
  { href: "/ensembles", label: "Ensembles" },
  { href: "/collections", label: "Collections" },
  { href: "/marques", label: "Marques" },
  { href: "/produits?on_sale=true", label: "Promos" },
];

export function SiteHeader({
  signedIn,
  cartCount,
  adminHome,
}: {
  signedIn: boolean;
  cartCount: number;
  adminHome: string | null;
}) {
  // The team's account page sits in the dashboard, next to the rest of their work.
  const account = signedIn
    ? { href: adminHome ? "/admin/compte" : "/compte", label: "Mon compte" }
    : { href: "/connexion", label: "Connexion" };
  const staff = adminHome ? [{ href: adminHome, label: "Tableau de bord" }] : [];

  return (
    <header className="entete sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur">
      <ScrollFlag />
      <div className="container-page flex h-16 items-center gap-2 md:h-[4.5rem] md:gap-2 lg:gap-6">
        <Link
          href="/"
          translate="no"
          className="mr-auto whitespace-nowrap font-display text-lg font-bold sm:text-xl tracking-tight text-ebene md:mr-0 lg:mr-4"
        >
          Rickie <span className="font-medium text-or-fonce">Collection</span>
        </Link>
        <Suspense>
          <DesktopNav links={SHOP_LINKS} />
        </Suspense>

        <div className="flex items-center gap-1 md:ml-auto">
          {staff.map((link) => (
            <Link key={link.href} href={link.href} className="btn btn-ghost btn-sm hidden md:inline-flex">
              Admin
            </Link>
          ))}
          <SearchDialog />
          <Link
            href={account.href}
            aria-label={account.label}
            // On phones the menu already holds this link, and the bar has no room for it.
            className="btn btn-ghost btn-sm !hidden !text-ink sm:!inline-flex"
          >
            <UserIcon />
            <span className="hidden whitespace-nowrap lg:inline">{account.label}</span>
          </Link>
          <Link href="/panier" className="btn btn-ghost btn-sm !text-ink md:max-lg:!px-2">
            <BagIcon />
            <span className="sr-only">Panier ({cartCount})</span>
            <span aria-hidden="true" className="hidden sm:inline md:hidden lg:inline">
              Panier
            </span>
            <span
              aria-hidden="true"
              key={cartCount}
              className={`entree badge min-w-6 justify-center tabular-nums ${
                cartCount ? "badge-promo" : "badge-neutre"
              }`}
            >
              {cartCount}
            </span>
          </Link>
          <Suspense>
            <MobileNav links={[...SHOP_LINKS, account, ...staff]} />
          </Suspense>
        </div>
      </div>
    </header>
  );
}
