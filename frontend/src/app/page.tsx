import Link from "@/components/ui/link";

import { ProductCard } from "@/components/catalog/ProductCard";
import { Strand, TEXTURES } from "@/components/catalog/strand";
import { Reveal } from "@/components/motion/reveal";
import { SlideBackdrop } from "@/components/motion/slide-backdrop";
import { ScrollStrands } from "@/components/motion/scroll-strands";
import { JsonLd } from "@/components/layout/json-ld";
import { HeaderBackdrop } from "@/components/layout/header-backdrop";
import { Words } from "@/components/motion/words";
import { ChevronIcon } from "@/components/ui/icons";
import { getT } from "@/lib/i18n/server";
import { SITE } from "@/lib/seo";
import { getCategories, searchProducts } from "@/services/catalog";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const t = await getT();
  const [latest, sales, categories] = await Promise.all([
    searchProducts({ page_size: "4" }),
    searchProducts({ page_size: "4", on_sale: "true" }),
    getCategories(),
  ]);

  return (
    <>
      <JsonLd
        data={{ "@type": "Organization", name: "Rickie Collection", url: SITE }}
      />
      <section className="bandeau">
        <HeaderBackdrop />
        <div className="mx-auto grid max-w-[78rem] grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
          <div className="flex flex-col justify-center px-6 py-12 sm:px-12 lg:py-20">
            <h1 className="text-[clamp(2.5rem,1.5rem+4vw,4.5rem)] font-bold leading-[1.02]">
              <Words text={t("La beauté de vos cheveux")} />
            </h1>
            <p className="entree mt-5 max-w-md text-lg text-white/75 [animation-delay:450ms]">
              {t("Perruques, mèches, soins et bijoux, expédiés chez vous au Canada et aux États-Unis.")}
            </p>
            <div className="cascade mt-8 flex flex-wrap gap-3">
              <Link href="/produits" className="btn btn-or">
                {t("Découvrir la boutique")}
              </Link>
              <Link
                href="/produits?on_sale=true"
                className="btn border-white/30 text-white hover:border-white"
              >
                {t("Voir les promos")}
              </Link>
            </div>
          </div>

          <div className="border-t border-white/10 px-6 py-8 sm:px-12 lg:border-l lg:border-t-0 lg:py-14">
            <h2 className="text-lg font-semibold text-or">{t("Choisissez votre texture")}</h2>
            <ul className="cascade mt-3 divide-y divide-white/10">
              {TEXTURES.map((texture, index) => (
                <li key={texture.value}>
                  <Link
                    href={`/produits?texture=${encodeURIComponent(texture.value)}`}
                    className="group flex items-center gap-4 py-5 lg:py-8"
                  >
                    <span className="w-24 font-display text-2xl font-semibold">
                      {t(texture.label)}
                    </span>
                    <Strand
                      texture={texture.value}
                      draw
                      delay={150 + index * 180}
                      className="meche-survol h-10 min-w-0 flex-1 text-or"
                    />
                    <ChevronIcon className="size-5 text-white/60 transition-transform duration-200 ease-sortie group-hover:translate-x-1" />
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {categories.length > 0 && (
        <nav aria-label={t("Catégories")} className="mt-6">
          <ul className="cascade flex flex-wrap gap-3">
            {categories
              .filter((category) => category.parent_id === null)
              .map((category) => (
                <li key={category.id}>
                  <Link
                    href={
                      category.slug === "parfums"
                        ? "/parfums"
                        : `/produits?category=${category.slug}`
                    }
                    className="btn btn-secondary"
                  >
                    {category.name}
                  </Link>
                </li>
              ))}
          </ul>
        </nav>
      )}

      <section className="mt-14">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-x-4">
          <h2 className="titre-page">{t("Nouveautés")}</h2>
          <Link href="/produits" className="lien shrink-0 py-2">
            {t("Tout voir")}
          </Link>
        </div>
        <Reveal className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
          {latest.items.map((product) => (
            <ProductCard key={product.id} product={product} currency="CAD" />
          ))}
        </Reveal>
      </section>

      {sales.items.length > 0 && (
        <section className="mt-14">
          <div className="mb-5 flex flex-wrap items-end justify-between gap-x-4">
            <h2 className="titre-page">{t("En promotion")}</h2>
            <Link href="/produits?on_sale=true" className="lien shrink-0 py-2">
              {t("Toutes les promos")}
            </Link>
          </div>
          <Reveal className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {sales.items.map((product) => (
              <ProductCard key={product.id} product={product} currency="CAD" />
            ))}
          </Reveal>
        </section>
      )}

      <section className="relative isolate mt-20 overflow-hidden rounded-card bg-ebene py-10 text-white">
        <SlideBackdrop
          images={[
            "/fonds/extensions.jpg",
            "/fonds/bijoux.jpg",
            "/fonds/soie.jpg",
            "/fonds/argan.jpg",
          ]}
        />
        <ScrollStrands />
        <Reveal className="mx-auto max-w-xl px-6 py-8 text-center">
          <h2 className="titre-page">{t("Devenez vendeur")}</h2>
          <p className="mt-3 text-white/75">
            {t("Partagez votre propre lien et touchez une commission sur chaque vente.")}
          </p>
          <div>
            <Link href="/vendeur" className="btn btn-or mt-6">
              {t("Créer ma boutique")}
            </Link>
          </div>
        </Reveal>
      </section>
    </>
  );
}
