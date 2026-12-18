import type { Metadata } from "next";
import Link from "next/link";

import { BundleCard } from "@/components/bundles/bundle-card";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getBundles } from "@/services/catalog";

export const metadata: Metadata = {
  title: "Ensembles",
  description: "Soins, maquillage, bijoux et accessoires réunis à un seul prix.",
};

export default async function BundlesPage({ searchParams }: { searchParams: SearchParams }) {
  const currency = toCurrency((await readParams(searchParams)).currency);
  const bundles = await getBundles(currency);

  return (
    <>
      <PageHeader title="Ensembles">
        <p className="max-w-prose text-muted">
          Soins, maquillage, bijoux et accessoires réunis à un seul prix. Chaque fiche précise si
          vous recevez un seul colis ou plusieurs.
        </p>
      </PageHeader>
      {bundles.length === 0 ? (
        <EmptyState
          title="Aucun ensemble pour le moment"
          detail="Tous les articles restent disponibles un par un dans la boutique."
        >
          <Link href="/produits" className="btn btn-primary">
            Voir la boutique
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
