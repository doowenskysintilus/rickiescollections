import Link from "@/components/ui/link";

import { BundleCard } from "@/components/bundles/bundle-card";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getBundles } from "@/services/catalog";

export const generateMetadata = titled(
  "Ensembles",
  "Soins, maquillage, bijoux et accessoires réunis à un seul prix.",
);

export default async function BundlesPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const bundles = await getBundles(currency);

  return (
    <>
      <PageHeader title={t("Ensembles")}>
        <p className="max-w-prose text-muted">
          {t("Soins, maquillage, bijoux et accessoires réunis à un seul prix. Chaque fiche précise si vous recevez un seul colis ou plusieurs.")}
        </p>
      </PageHeader>
      {bundles.length === 0 ? (
        <EmptyState
          title={t("Aucun ensemble pour le moment")}
          detail={t("Tous les articles restent disponibles un par un dans la boutique.")}
        >
          <Link href="/produits" className="btn btn-primary">
            {t("Voir la boutique")}
          </Link>
        </EmptyState>
      ) : (
        <ul className="cascade grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {bundles.map((bundle) => (
            <li key={bundle.id}>
              <BundleCard bundle={bundle} currency={currency} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
