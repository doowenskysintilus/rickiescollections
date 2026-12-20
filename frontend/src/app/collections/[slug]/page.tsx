/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import Link from "@/components/ui/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { ProductCard } from "@/components/catalog/ProductCard";
import { LookBuilder } from "@/components/collections/look-builder";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { getT } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { sharing, summary } from "@/lib/seo";
import { getCollection } from "@/services/catalog";

type Props = { params: Promise<{ slug: string }>; searchParams: SearchParams };

const loadCollection = cache(getCollection);

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const t = await getT();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const collection = await loadCollection((await params).slug, currency);
  if (!collection) return { title: t("Collection introuvable") };
  return {
    title: collection.title,
    description: summary(collection.description),
    openGraph: sharing(
      t.locale,
      `/collections/${collection.slug}`,
      collection.image_url ?? undefined,
    ),
  };
}

export default async function CollectionPage({ params, searchParams }: Props) {
  const t = await getT();
  const { currency: wanted, m } = await readParams(searchParams);
  const currency = toCurrency(wanted);
  const collection = await loadCollection((await params).slug, currency);
  if (!collection) notFound();
  const back = (
    <Link href={`/collections?currency=${currency}`} className="lien inline-block py-1 text-sm">
      {t("Toutes les collections et les looks")}
    </Link>
  );

  if (collection.kind === "COLLECTION") {
    return (
      <>
        <PageHeader title={collection.title}>
          {collection.description && (
            <p className="max-w-prose whitespace-pre-line text-muted">{collection.description}</p>
          )}
          {back}
        </PageHeader>
        <ul className="grid grid-cols-2 gap-4 sm:gap-5 lg:grid-cols-4">
          {collection.items.map(({ product }) => (
            <li key={product.id} className="min-w-0">
              <ProductCard product={product} currency={currency} />
            </li>
          ))}
        </ul>
      </>
    );
  }

  return (
    <>
      <PageHeader title={collection.title}>{back}</PageHeader>
      <Notice code={m} />
      <div className="grid items-start gap-8 md:grid-cols-2 lg:gap-12">
        <div className="md:sticky md:top-24">
          {collection.image_url && (
            <img
              src={collection.image_url}
              alt={t("Le look {0}", collection.title)}
              width={600}
              height={750}
              className="card aspect-[4/5] w-full object-cover"
            />
          )}
          {collection.description && (
            <p className="mt-4 max-w-prose whitespace-pre-line leading-relaxed text-muted">
              {collection.description}
            </p>
          )}
        </div>
        <div className="min-w-0">
          <div className="mb-6 rounded-control bg-prune-pale p-4 text-sm">
            <p>
              <strong>{t("Chaque pièce est vendue séparément.")}</strong>{" "}{t("Elles peuvent venir de fournisseurs différents et arriver en plusieurs colis, à des dates différentes. Chaque colis a son propre suivi, visible dans votre commande.")}
            </p>
          </div>
          <LookBuilder key={currency} look={collection} />
          <p className="mt-4 text-sm text-muted">
            {t("Prix en {0}.", currency)}{" "}
            <Link
              href={`?currency=${currency === "CAD" ? "USD" : "CAD"}`}
              scroll={false}
              className="lien"
            >
              {t("Voir en {0}", currency === "CAD" ? "USD" : "CAD")}
            </Link>
            {t(". Chaque pièce suit ses propres")}{" "}
            <Link href="/retours" className="lien">
              {t("conditions de retour")}
            </Link>
            .
          </p>
        </div>
      </div>
    </>
  );
}
