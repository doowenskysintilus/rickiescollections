import Link from "@/components/ui/link";

import { CollectionCard } from "@/components/collections/collection-card";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getCollections } from "@/services/catalog";

export const generateMetadata = titled(
  "Collections et looks",
  "Des sélections par style et par saison, et des looks à acheter pièce par pièce.",
);

export default async function CollectionsPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const all = await getCollections(currency);
  const looks = all.filter((c) => c.kind === "LOOK");
  const collections = all.filter((c) => c.kind === "COLLECTION");

  return (
    <>
      <PageHeader title={t("Collections et looks")}>
        <p className="max-w-prose text-muted">
          {t("Des sélections par style et par saison, et des looks composés pièce par pièce. Vous achetez le look entier ou seulement les pièces qui vous plaisent.")}
        </p>
      </PageHeader>
      {all.length === 0 ? (
        <EmptyState
          title={t("Aucune collection pour le moment")}
          detail={t("Tous les articles restent disponibles dans la boutique.")}
        >
          <Link href="/produits" className="btn btn-primary">
            {t("Voir la boutique")}
          </Link>
        </EmptyState>
      ) : (
        <div className="space-y-12">
          {looks.length > 0 && (
            <section aria-labelledby="looks">
              <h2 id="looks" className="titre-section mb-4">
                {t("Looks")}
              </h2>
              <ul className="grid grid-cols-2 gap-4 sm:gap-5 lg:grid-cols-4">
                {looks.map((look) => (
                  <li key={look.id}>
                    <CollectionCard collection={look} currency={currency} />
                  </li>
                ))}
              </ul>
            </section>
          )}
          {collections.length > 0 && (
            <section aria-labelledby="collections">
              <h2 id="collections" className="titre-section mb-4">
                {t("Collections")}
              </h2>
              <ul className="grid gap-4 sm:grid-cols-2 sm:gap-5 lg:grid-cols-3">
                {collections.map((collection) => (
                  <li key={collection.id}>
                    <CollectionCard collection={collection} currency={currency} />
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}
    </>
  );
}
