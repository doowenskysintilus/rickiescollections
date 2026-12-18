/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Price } from "@/components/product/Price";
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
          {bundles.map((bundle) => {
            const photos = bundle.image_url
              ? [bundle.image_url]
              : bundle.items.flatMap((i) => i.choices[0]?.image_url ?? []).slice(0, 4);
            const cheaper = Number(bundle.separate_price) > Number(bundle.price);
            return (
              <li key={bundle.id}>
                <Link
                  href={`/ensembles/${bundle.slug}?currency=${currency}`}
                  className="card flex h-full flex-col overflow-hidden transition-shadow duration-300 hover:shadow-raised"
                >
                  <span
                    className={`grid aspect-[4/3] gap-0.5 bg-prune-pale ${photos.length > 1 ? "grid-cols-2" : ""}`}
                  >
                    {photos.map((url, i) => (
                      <img
                        key={i}
                        src={url}
                        alt=""
                        width={400}
                        height={300}
                        loading="lazy"
                        className={`h-full min-h-0 w-full object-cover ${photos.length === 3 && i === 0 ? "row-span-2" : ""}`}
                      />
                    ))}
                  </span>
                  <span className="flex flex-1 flex-col p-5">
                    <h2 className="text-lg font-semibold leading-snug">{bundle.title}</h2>
                    <span className="mt-1 text-sm text-muted">
                      {bundle.items
                        .map((i) => i.label || i.choices[0]?.title)
                        .filter(Boolean)
                        .join(", ")}
                    </span>
                    <span className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-4">
                      {bundle.price && (
                        <span className="text-lg">
                          {bundle.price_varies && <span className="text-sm">Dès </span>}
                          <Price
                            price={bundle.price}
                            compareAt={cheaper ? bundle.separate_price : null}
                            currency={bundle.currency}
                          />
                        </span>
                      )}
                      <span className={`badge ${bundle.in_stock ? "badge-neutre" : "badge-danger"}`}>
                        {!bundle.in_stock
                          ? "Épuisé"
                          : bundle.physical
                            ? "Un colis assemblé"
                            : bundle.max_parcels > 1
                              ? `Jusqu’à ${bundle.max_parcels} colis`
                              : "Non assemblé"}
                      </span>
                    </span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
