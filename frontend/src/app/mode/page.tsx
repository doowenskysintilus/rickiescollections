import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { CollectionCard } from "@/components/collections/collection-card";
import { PageHeader } from "@/components/layout/page-header";
import { ProductCard } from "@/components/catalog/ProductCard";
import { Reveal } from "@/components/motion/reveal";
import { ChevronIcon } from "@/components/ui/icons";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getCollections, searchProducts } from "@/services/catalog";
import type { Currency, Product } from "@/types/catalog";
import { DEPARTMENTS } from "@/types/fashion";

export const generateMetadata = titled("Mode");

function Shelf({
  id,
  title,
  href,
  items,
  currency,
}: {
  id: string;
  title: string;
  href: string;
  items: Product[];
  currency: Currency;
}) {
  const t = useT();
  if (items.length === 0) return null;
  return (
    <section aria-labelledby={id} className="mt-12">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-x-4">
        <h2 id={id} className="titre-page">
          {title}
        </h2>
        <Link href={href} className="lien shrink-0 py-2">
          {t("Tout voir")}
        </Link>
      </div>
      <Reveal className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
        {items.map((product) => (
          <ProductCard key={product.id} product={product} currency={currency} />
        ))}
      </Reveal>
    </section>
  );
}

export default async function FashionPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const mode = { category: "mode", page_size: "4", currency };
  const [latest, popular, collections] = await Promise.all([
    searchProducts({ ...mode, sort: "recent" }),
    searchProducts({ ...mode, sort: "popular" }),
    getCollections(currency),
  ]);
  const looks = collections.filter((c) => c.kind === "LOOK").slice(0, 4);
  // Before the first sales, "popular" only repeats the newest items.
  const sameItems = popular.items.map((p) => p.id).join() === latest.items.map((p) => p.id).join();

  return (
    <>
      <PageHeader title={t("Mode")} count={latest.total}>
        <p className="max-w-prose text-white/75">
          {t("Vêtements, chaussures, sacs et accessoires. Chaque fiche reprend ce que la marque ou le fournisseur indique, matières et guide des tailles compris.")}
        </p>
      </PageHeader>

      <nav aria-label={t("Rayons de la mode")}>
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {Object.entries(DEPARTMENTS).map(([key, department]) => (
            <li key={key}>
              <Link
                href={`/mode/${key}`}
                className="card group flex h-full items-center justify-between gap-3 p-4 sm:p-5"
              >
                <span className="font-display text-xl font-semibold sm:text-2xl">
                  {t.text(department.title)}
                </span>
                <ChevronIcon className="size-5 shrink-0 text-muted transition-transform duration-200 ease-sortie group-hover:translate-x-1" />
              </Link>
            </li>
          ))}
          <li>
            <Link
              href="/collections"
              className="card group flex h-full items-center justify-between gap-3 bg-prune-pale p-4 sm:p-5"
            >
              <span className="font-display text-xl font-semibold sm:text-2xl">{t("Looks")}</span>
              <ChevronIcon className="size-5 shrink-0 text-muted transition-transform duration-200 ease-sortie group-hover:translate-x-1" />
            </Link>
          </li>
        </ul>
      </nav>

      {looks.length > 0 && (
        <section aria-labelledby="looks" className="mt-12">
          <div className="mb-5 flex flex-wrap items-end justify-between gap-x-4">
            <h2 id="looks" className="titre-page">
              {t("Looks à composer")}
            </h2>
            <Link href="/collections" className="lien shrink-0 py-2">
              {t("Toutes les collections")}
            </Link>
          </div>
          <ul className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {looks.map((look) => (
              <li key={look.id}>
                <CollectionCard collection={look} currency={currency} />
              </li>
            ))}
          </ul>
        </section>
      )}

      <Shelf
        id="nouveautes"
        title={t("Nouveautés")}
        href={`/produits?category=mode&sort=recent&currency=${currency}`}
        items={latest.items}
        currency={currency}
      />
      <Shelf
        id="meilleures-ventes"
        title={t("Meilleures ventes")}
        href={`/produits?category=mode&sort=popular&currency=${currency}`}
        items={sameItems ? [] : popular.items}
        currency={currency}
      />

      {latest.total === 0 && (
        <p className="mt-10 max-w-prose text-muted">
          {t("Les premiers articles arrivent dès que leur fournisseur, leurs tailles et leur livraison au Canada ou aux États-Unis sont vérifiés.")}
        </p>
      )}

      <div className="mt-10 flex flex-wrap gap-x-6 gap-y-2">
        <Link href="/mode/comparer" className="lien py-2">
          {t("Ma comparaison")}
        </Link>
        <Link href="/retours" className="lien py-2">
          {t("Politique de retour")}
        </Link>
      </div>
    </>
  );
}
