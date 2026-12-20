/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import Link from "@/components/ui/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { BundleConfigurator } from "@/components/bundles/bundle-configurator";
import { DeliveryNote } from "@/components/bundles/delivery-note";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { getT } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { sharing, summary } from "@/lib/seo";
import { getBundle } from "@/services/catalog";

type Props = { params: Promise<{ slug: string }>; searchParams: SearchParams };

const COUNTRIES: Record<string, string> = { CA: "Canada", US: "États-Unis" };
const loadBundle = cache(getBundle);

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const t = await getT();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const bundle = await loadBundle((await params).slug, currency);
  if (!bundle) return { title: t("Ensemble introuvable") };
  const image = bundle.image_url ?? bundle.items[0]?.choices[0]?.image_url;
  return {
    title: bundle.title,
    description: summary(bundle.description),
    openGraph: sharing(t.locale, `/ensembles/${bundle.slug}`, image ?? undefined),
  };
}

export default async function BundlePage({ params, searchParams }: Props) {
  const t = await getT();
  const { currency: wanted, m } = await readParams(searchParams);
  const currency = toCurrency(wanted);
  const bundle = await loadBundle((await params).slug, currency);
  if (!bundle) notFound();
  const photos = bundle.image_url
    ? [bundle.image_url]
    : bundle.items.flatMap((i) => i.choices[0]?.image_url ?? []).slice(0, 4);

  return (
    <>
      <PageHeader title={bundle.title}>
        <Link href="/ensembles" className="lien inline-block py-1 text-sm">
          {t("Tous les ensembles")}
        </Link>
      </PageHeader>
      <Notice code={m} />
      <div className="grid items-start gap-8 md:grid-cols-2 lg:gap-12">
        <div className="md:sticky md:top-24">
          <div
            className={`card grid aspect-square gap-1 overflow-hidden ${photos.length > 1 ? "grid-cols-2" : ""}`}
          >
            {photos.map((url, i) => (
              <img
                key={i}
                src={url}
                alt={i === 0 ? t("Articles de l’ensemble {0}", bundle.title) : ""}
                width={600}
                height={600}
                className={`h-full min-h-0 w-full object-cover ${photos.length === 3 && i === 0 ? "col-span-2" : ""}`}
              />
            ))}
          </div>
          {!bundle.physical && photos.length > 0 && (
            <p className="mt-2 text-sm text-muted">
              {t("Photos des articles. Ils ne sont pas présentés dans un coffret commun.")}
            </p>
          )}
        </div>
        <div className="min-w-0">
          {bundle.description && (
            <p className="mb-6 max-w-prose whitespace-pre-line leading-relaxed text-muted">
              {bundle.description}
            </p>
          )}
          <div className="mb-8 rounded-control bg-prune-pale p-4">
            <DeliveryNote physical={bundle.physical} maxParcels={bundle.max_parcels} />
            <p className="mt-1 text-sm">
              {t("Livraison : {0}", bundle.destinations.map((d) => t.text(COUNTRIES[d] ?? d)).join(t.text(" et ")))}
            </p>
          </div>
          <BundleConfigurator key={currency} bundle={bundle} />
          <p className="mt-4 text-sm text-muted">
            {t("Prix en {0}.", currency)}{" "}
            <Link
              href={`?currency=${currency === "CAD" ? "USD" : "CAD"}`}
              scroll={false}
              className="lien"
            >
              {t("Voir en {0}", currency === "CAD" ? "USD" : "CAD")}
            </Link>
            {t(". Si un retour est accepté pour un seul article, il est remboursé à sa part du prix de l’ensemble. Voir les")}{" "}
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
