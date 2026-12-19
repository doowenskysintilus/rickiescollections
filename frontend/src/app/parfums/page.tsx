import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { ProductCard } from "@/components/catalog/ProductCard";
import { Reveal } from "@/components/motion/reveal";
import { EmptyState } from "@/components/ui/empty-state";
import { ChevronIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { searchProducts } from "@/services/catalog";
import { AUDIENCES, FAMILIES, INTENSITIES, OCCASIONS, SEASONS } from "@/types/fragrance";

export const metadata: Metadata = { title: "Parfums" };

const SHOP = "/produits?type=FRAGRANCE";
const SEARCH = [
  ["family", "Famille", FAMILIES],
  ["intensity", "Intensité", INTENSITIES],
  ["occasion", "Occasion", OCCASIONS],
  ["season", "Saison", SEASONS],
] as const;

export default async function PerfumesPage({ searchParams }: { searchParams: SearchParams }) {
  const currency = toCurrency((await readParams(searchParams)).currency);
  const { items, total } = await searchProducts({
    type: "FRAGRANCE",
    sort: "popular",
    page_size: "100",
    currency,
  });
  const brands = [...new Map(items.map((p) => [p.brand.slug, p.brand])).values()].sort((a, b) =>
    a.name.localeCompare(b.name, "fr"),
  );

  return (
    <>
      <PageHeader title="Parfums" count={total}>
        <p className="max-w-prose text-white/75">
          Chaque fiche reprend uniquement ce que la marque indique : notes, concentration, famille.
          Les parfums sont expédiés seulement là où leur transport a été vérifié.
        </p>
      </PageHeader>

      <section aria-labelledby="pour-qui">
        <h2 id="pour-qui" className="titre-section">
          Pour qui
        </h2>
        <ul className="mt-4 grid gap-3 sm:grid-cols-3">
          {(Object.keys(AUDIENCES) as (keyof typeof AUDIENCES)[]).map((key) => (
            <li key={key}>
              <Link
                href={`${SHOP}&audience=${key}`}
                className="card group flex items-center justify-between gap-4 p-5"
              >
                <span>
                  <span className="block font-display text-2xl font-semibold">
                    {AUDIENCES[key]}
                  </span>
                </span>
                <ChevronIcon className="size-5 text-muted transition-transform duration-200 ease-sortie group-hover:translate-x-1" />
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <div className="mt-10 grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section aria-labelledby="familles">
          <h2 id="familles" className="titre-section">
            Familles olfactives
          </h2>
          <ul className="mt-4 flex flex-wrap gap-2">
            {Object.entries(FAMILIES).map(([key, label]) => (
              <li key={key}>
                <Link href={`${SHOP}&family=${key}`} className="btn btn-secondary">
                  {label}
                </Link>
              </li>
            ))}
          </ul>

          {brands.length > 0 && (
            <>
              <h2 className="titre-section mt-8">Marques</h2>
              <ul className="mt-4 flex flex-wrap gap-2">
                {brands.map((brand) => (
                  <li key={brand.slug}>
                    <Link href={`${SHOP}&brand=${brand.slug}`} className="btn btn-secondary">
                      {brand.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </>
          )}

          <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2">
            <Link href="/produits?category=coffrets-parfum" className="lien py-2">
              Coffrets parfumés
            </Link>
            <Link href="/ensembles" className="lien py-2">
              Ensembles et coffrets cadeaux
            </Link>
            <Link href="/parfums/comparer" className="lien py-2">
              Ma comparaison
            </Link>
          </div>
        </section>

        {/* A plain GET form: the results page reads the same filters. */}
        <form
          action="/produits"
          role="search"
          aria-labelledby="trouver"
          className="card space-y-4 p-5"
        >
          <h2 id="trouver" className="titre-section">
            Trouver mon parfum
          </h2>
          <input type="hidden" name="type" value="FRAGRANCE" />
          <input type="hidden" name="currency" value={currency} />
          {SEARCH.map(([name, label, options]) => (
            <div key={name}>
              <label htmlFor={`trouver-${name}`} className="label">
                {label}
              </label>
              <select id={`trouver-${name}`} name={name} defaultValue="" className="input">
                <option value="">Peu importe</option>
                {Object.entries(options).map(([value, text]) => (
                  <option key={value} value={value}>
                    {text}
                  </option>
                ))}
              </select>
            </div>
          ))}
          <div>
            <label htmlFor="trouver-note" className="label">
              Une note que vous aimez
            </label>
            <input
              id="trouver-note"
              name="note"
              maxLength={60}
              autoComplete="off"
              placeholder="Rose, vanille, cèdre…"
              className="input"
            />
          </div>
          <div>
            <label htmlFor="trouver-budget" className="label">
              Budget maximum ({currency})
            </label>
            <input
              id="trouver-budget"
              name="max_price"
              type="number"
              inputMode="decimal"
              min="0"
              className="input"
            />
          </div>
          <SubmitButton className="btn btn-primary w-full">Voir les parfums</SubmitButton>
        </form>
      </div>

      <section aria-labelledby="meilleures-ventes" className="mt-12">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-x-4">
          <h2 id="meilleures-ventes" className="titre-page">
            Nos parfums
          </h2>
          {total > 0 && (
            <Link href={`${SHOP}&sort=popular`} className="lien shrink-0 py-2">
              Tout voir
            </Link>
          )}
        </div>
        {items.length === 0 ? (
          <EmptyState
            title="Aucun parfum en vente pour l’instant"
            detail="Nos parfums arrivent dès que leurs fournisseurs et leur transport sont vérifiés."
          >
            <Link href="/produits" className="btn btn-primary">
              Voir la boutique
            </Link>
          </EmptyState>
        ) : (
          <Reveal className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {items.slice(0, 8).map((product) => (
              <ProductCard key={product.id} product={product} currency={currency} />
            ))}
          </Reveal>
        )}
      </section>
    </>
  );
}
