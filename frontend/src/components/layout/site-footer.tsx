import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { INFO_PAGES } from "@/lib/company";

const COLUMNS = [
  {
    title: "Boutique",
    links: [
      ["/produits", "Tous les produits"],
      ["/mode", "Mode"],
      ["/ensembles", "Ensembles"],
      ["/collections", "Collections et looks"],
      ["/produits?on_sale=true", "Promotions"],
      ["/marques", "Marques"],
    ],
  },
  {
    title: "Votre espace",
    links: [
      ["/compte", "Compte"],
      ["/panier", "Panier d’achat"],
      ["/inscription", "Inscription"],
      ["/vendeur", "Devenir vendeur"],
    ],
  },
  { title: "Informations", links: INFO_PAGES },
] as const;

export function SiteFooter() {
  const t = useT();
  return (
    <footer className="mt-20 bg-ebene text-white">
      <div className="container-page grid gap-10 py-12 sm:grid-cols-2 lg:grid-cols-[1.5fr_1fr_1fr_1fr]">
        <div>
          <p translate="no" className="font-display text-xl font-bold">
            Rickie <span className="font-medium text-or">Collection</span>
          </p>
          <p className="mt-3 max-w-xs text-sm text-white/70">
            {t("Perruques, mèches, soins capillaires et bijoux pour le Canada et les États-Unis.")}
          </p>
        </div>
        {COLUMNS.map((column) => (
          <nav key={column.title} aria-label={t(column.title)}>
            <p className="text-sm font-semibold text-or">{t(column.title)}</p>
            <ul className="mt-2">
              {column.links.map(([href, label]) => (
                <li key={href}>
                  <Link href={href} className="inline-block py-2 text-sm text-white/80 hover:text-white">
                    {t(label)}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <p className="border-t border-white/10 px-5 py-5 text-center text-sm text-white/60">
        {t("Version de développement : produits fictifs, aucun article ne sera expédié.")}
      </p>
    </footer>
  );
}
