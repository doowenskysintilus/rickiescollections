import type { Metadata } from "next";
import Link from "@/components/ui/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { JsonLd } from "@/components/layout/json-ld";
import { PageHeader } from "@/components/layout/page-header";
import { ProductCard } from "@/components/catalog/ProductCard";
import { FashionFacts } from "@/components/product/fashion-facts";
import { FragranceFacts } from "@/components/product/fragrance-facts";
import { Gallery } from "@/components/product/gallery";
import { ReviewSection, type Reviews } from "@/components/product/reviews";
import { SizeGuideTable } from "@/components/product/size-guide";
import { VariantChooser } from "@/components/product/variant-chooser";
import { ChevronIcon, HeartIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { addToCompare, toggleFavorite } from "@/features/catalog/shopper-actions";
import { localPath } from "@/lib/i18n/core";
import { getT } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { SITE, sharing, summary } from "@/lib/seo";
import { api } from "@/services/api";
import { getProduct, getSimilar } from "@/services/catalog";
import { getMe } from "@/services/session";
import type { Product } from "@/types/catalog";
import { isFashion } from "@/types/fashion";

type Props = { params: Promise<{ slug: string }>; searchParams: SearchParams };

const loadProduct = cache(getProduct);

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const t = await getT();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const product = await loadProduct((await params).slug, currency);
  if (!product) return { title: t("Produit introuvable") };
  const path = `/produits/${product.slug}`;
  return {
    title: product.title,
    description: summary(product.description),
    openGraph: sharing(t.locale, path, product.images[0]?.url),
  };
}

const MARKETS: Record<string, string> = {
  CA: "Canada",
  US: "États-Unis",
  EU: "Union européenne",
};

export default async function ProductDetailPage({ params, searchParams }: Props) {
  const t = await getT();
  const { slug } = await params;
  const { currency: code, m } = await readParams(searchParams);
  const currency = toCurrency(code);
  const [product, me, similar, reviews] = await Promise.all([
    loadProduct(slug, currency),
    getMe(),
    getSimilar(slug, currency),
    api<Reviews>(`/products/${encodeURIComponent(slug)}/reviews`),
  ]);
  if (!product) notFound();
  const favorites = me ? await api<{ items: Product[] }>("/account/favorites") : null;
  const isFavorite = favorites?.ok && favorites.data.items.some((p) => p.id === product.id);
  const path = localPath(t.locale, `/produits/${product.slug}`);
  const rated = reviews.ok && reviews.data.count > 0;
  const perfume = product.product_type === "FRAGRANCE";

  return (
    <>
      <JsonLd
        data={{
          "@type": "Product",
          name: product.title,
          description: product.description,
          image: product.images.map((image) => new URL(image.url, SITE).href),
          brand: { "@type": "Brand", name: product.brand.name },
          category: product.category.name,
          offers: product.variants.map((variant) => ({
            "@type": "Offer",
            sku: variant.sku,
            name: t.variant(variant.name),
            price: variant.price,
            priceCurrency: variant.currency,
            availability: `https://schema.org/${variant.in_stock ? "InStock" : "OutOfStock"}`,
            url: SITE + path,
          })),
          ...(rated && {
            aggregateRating: {
              "@type": "AggregateRating",
              ratingValue: reviews.data.average,
              reviewCount: reviews.data.count,
            },
            review: reviews.data.items.slice(0, 5).map((review) => ({
              "@type": "Review",
              author: { "@type": "Person", name: review.author },
              datePublished: review.date,
              reviewBody: review.comment,
              reviewRating: { "@type": "Rating", ratingValue: review.rating },
            })),
          }),
        }}
      />
      <JsonLd
        data={{
          "@type": "BreadcrumbList",
          itemListElement: [
            [t("Boutique"), "/produits"],
            [product.category.name, `/produits?category=${product.category.slug}`],
            [product.title, `/produits/${product.slug}`],
          ].map(([name, href], i) => ({
            "@type": "ListItem",
            position: i + 1,
            name,
            item: SITE + localPath(t.locale, href),
          })),
        }}
      />
      <PageHeader title={product.title}>
        <nav aria-label={t("Fil d’Ariane")}>
          <ol className="flex flex-wrap items-center gap-1 text-sm text-muted">
            <li>
              <Link href="/produits" className="lien">
                {t("Boutique")}
              </Link>
            </li>
            <ChevronIcon className="size-4" />
            <li>
              <Link href={`/produits?category=${product.category.slug}`} className="lien">
                {product.category.name}
              </Link>
            </li>
            <ChevronIcon className="size-4" />
            <li aria-current="page" className="min-w-0 truncate">
              {product.title}
            </li>
          </ol>
        </nav>
      </PageHeader>

      <div className="grid items-start gap-8 md:grid-cols-2 lg:gap-12">
        <Gallery title={product.title} images={product.images} videos={product.videos} />

        <div className="cascade min-w-0">
          <Link href={`/produits?brand=${product.brand.slug}`} className="lien inline-block py-1">
            {product.brand.name}
          </Link>
          <div className="mt-3 flex flex-wrap gap-2">
            <form action={toggleFavorite}>
              <input type="hidden" name="product_id" value={product.id} />
              <input type="hidden" name="on" value={isFavorite ? "1" : "0"} />
              <input type="hidden" name="back" value={`/produits/${product.slug}`} />
              <SubmitButton className="btn btn-secondary btn-sm" aria-pressed={Boolean(isFavorite)}>
                <HeartIcon filled={Boolean(isFavorite)} className="size-4 text-prune" />
                {isFavorite ? t("Dans mes favoris") : t("Ajouter aux favoris")}
              </SubmitButton>
            </form>
            {(perfume || isFashion(product.product_type)) && (
              <form action={addToCompare}>
                <input type="hidden" name="slug" value={product.slug} />
                <input type="hidden" name="kind" value={perfume ? "parfum" : "mode"} />
                <SubmitButton className="btn btn-secondary btn-sm">{t("Comparer")}</SubmitButton>
              </form>
            )}
          </div>
          <p className="mt-2 max-w-prose whitespace-pre-line leading-relaxed text-muted">
            {product.description}
          </p>

          {product.fragrance && <FragranceFacts fragrance={product.fragrance} />}
          {product.fashion && <FashionFacts fashion={product.fashion} />}
          {product.size_guide && (
            <SizeGuideTable guide={product.size_guide} brand={product.brand.name} />
          )}
          {product.return_policy && (
            <p className="mt-4 max-w-prose text-sm text-muted">
              <span className="font-semibold text-ink">{t("Retours :")}{" "}</span>
              {product.return_policy.final_sale
                ? t("vente finale, article repris seulement s’il est défectueux ou si ce n’est pas le bon.")
                : product.return_policy.return_days === null
                  ? t("repris s’il est défectueux ou si ce n’est pas le bon.")
                  : t("{0} jours après la livraison{1}.", product.return_policy.return_days, product.return_policy.exchange_allowed ? t(", échange de taille ou de couleur possible") : "")}
              {product.return_policy.conditions && ` ${product.return_policy.conditions}.`}
            </p>
          )}

          <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
            <h2 className="titre-section">{t("Options")}</h2>
            <div
              role="group"
              aria-label={t("Devise")}
              className="flex rounded-control bg-surface p-1 shadow-card"
            >
              {["CAD", "USD"].map((code) => (
                <Link
                  key={code}
                  href={`?currency=${code}`}
                  replace
                  scroll={false}
                  aria-current={code === currency ? "true" : undefined}
                  className="rounded-lg px-4 py-2 text-sm font-semibold text-muted transition-colors aria-[current=true]:bg-ebene aria-[current=true]:text-white"
                >
                  {code}
                </Link>
              ))}
            </div>
          </div>

          <VariantChooser variants={product.variants} />

          {product.cosmetic && (
            <section aria-labelledby="composition" className="mt-8">
              <h2 id="composition" className="titre-section">
                {t("Composition et informations")}
              </h2>
              <dl className="mt-3 space-y-3 text-sm">
                <div>
                  <dt className="font-semibold">{t("Ingrédients (INCI)")}</dt>
                  <dd className="mt-1 break-words leading-relaxed text-muted">
                    {product.cosmetic.ingredients || t("Liste non communiquée.")}
                  </dd>
                </div>
                {product.cosmetic.country_of_manufacture && (
                  <div className="flex gap-2">
                    <dt className="font-semibold">{t("Fabriqué en :")}</dt>
                    <dd>{product.cosmetic.country_of_manufacture}</dd>
                  </div>
                )}
                {product.cosmetic.period_after_opening_months && (
                  <div className="flex gap-2">
                    <dt className="font-semibold">{t("Après ouverture :")}</dt>
                    <dd>{t("à utiliser sous {0} mois", product.cosmetic.period_after_opening_months)}</dd>
                  </div>
                )}
                {product.cosmetic.approved_markets.length > 0 && (
                  <div className="flex gap-2">
                    <dt className="font-semibold">{t("Conformité vérifiée pour :")}</dt>
                    <dd>
                      {product.cosmetic.approved_markets.map((m) => t.text(MARKETS[m] ?? m)).join(", ")}
                    </dd>
                  </div>
                )}
              </dl>
              <p className="mt-3 text-sm text-muted">
                {t("En cas d’allergie connue, lisez la liste des ingrédients avant l’achat. Un produit ouvert ou dont l’opercule est retiré n’est pas remis en vente : son retour est examiné au cas par cas.")}
              </p>
            </section>
          )}
        </div>
      </div>

      {reviews.ok && (
        <ReviewSection
          slug={product.slug}
          reviews={reviews.data}
          signedIn={Boolean(me)}
          message={m}
        />
      )}

      {similar.length > 0 && (
        <section aria-labelledby="similaires" className="mt-12">
          <h2 id="similaires" className="titre-section">
            {perfume ? t("Parfums proches") : t("Vous aimerez aussi")}
          </h2>
          {perfume && (
            <p className="mt-1 text-sm text-muted">
              {t("Choisis d’après les notes, la famille et le public indiqués par les marques.")}
            </p>
          )}
          <div className="mt-4 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {similar.map((other) => (
              <ProductCard key={other.id} product={other} currency={currency} />
            ))}
          </div>
        </section>
      )}
    </>
  );
}
