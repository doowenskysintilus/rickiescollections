import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { Reveal } from "@/components/motion/reveal";
import { EmptyState } from "@/components/ui/empty-state";
import { ChevronIcon } from "@/components/ui/icons";
import { getT, titled } from "@/lib/i18n/server";
import { getBrands } from "@/services/catalog";

export const generateMetadata = titled("Marques");
export const dynamic = "force-dynamic";

export default async function BrandsPage() {
  const t = await getT();
  const brands = await getBrands();
  return (
    <>
      <PageHeader title={t("Nos marques")}>
        <p className="text-muted">{t("Les marques proposées dans la boutique.")}</p>
      </PageHeader>
      {brands.length === 0 ? (
        <EmptyState
          title={t("Aucune marque pour le moment")}
          detail={t("Les marques apparaîtront ici dès leur publication.")}
        />
      ) : (
        <Reveal className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {brands.map((brand) => (
            <Link
              key={brand.id}
              href={`/produits?brand=${brand.slug}`}
              className="group card flex min-w-0 flex-col p-6"
            >
              <span
                aria-hidden="true"
                translate="no"
                className="grid size-14 place-items-center rounded-full bg-ebene font-display text-xl font-bold text-or"
              >
                {brand.name.slice(0, 1)}
              </span>
              <h2 translate="no" className="titre-section mt-5">
                {brand.name}
              </h2>
              <p className="mt-2 line-clamp-3 text-muted">{brand.description}</p>
              <p className="mt-auto flex items-center gap-1 pt-5 font-semibold text-prune">
                {t("Voir les produits")}
                <ChevronIcon className="size-4 transition-transform duration-200 ease-sortie group-hover:translate-x-1" />
              </p>
            </Link>
          ))}
        </Reveal>
      )}
    </>
  );
}
