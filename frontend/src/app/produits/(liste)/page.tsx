import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { FilterPanel } from "@/components/catalog/filter-panel";
import { ProductCard } from "@/components/catalog/ProductCard";
import { TEXTURES } from "@/components/catalog/strand";
import { Reveal } from "@/components/motion/reveal";
import { EmptyState } from "@/components/ui/empty-state";
import { CloseIcon } from "@/components/ui/icons";
import { Pagination } from "@/components/ui/pagination";
import { SubmitButton } from "@/components/ui/submit-button";
import { categoryPath } from "@/lib/categories";
import { formatMoney } from "@/lib/format";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getBrands, getCategories, searchProducts } from "@/services/catalog";

export const metadata: Metadata = { title: "Boutique" };

const PAGE_SIZE = 24;
const FILTERS = [
  "q",
  "category",
  "brand",
  "texture",
  "length",
  "color",
  "max_price",
  "on_sale",
] as const;

function Select({
  label,
  name,
  value,
  children,
}: {
  label: string;
  name: string;
  value?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <label htmlFor={`filtre-${name}`} className="label">
        {label}
      </label>
      <select
        id={`filtre-${name}`}
        name={name}
        defaultValue={value}
        key={value}
        className="input"
      >
        {children}
      </select>
    </div>
  );
}

export default async function CatalogPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  const [{ items, total }, brands, categories] = await Promise.all([
    searchProducts({ ...params, currency }),
    getBrands(),
    getCategories(),
  ]);

  const options = categories
    .map((category) => ({ ...category, path: categoryPath(category, categories) }))
    .sort((a, b) => a.path.localeCompare(b.path, "fr"));

  const active = FILTERS.filter((key) => params[key]);
  const labelFor = (key: (typeof FILTERS)[number]) => {
    const value = params[key];
    if (key === "category") return options.find((c) => c.slug === value)?.path ?? value;
    if (key === "brand") return brands.find((b) => b.slug === value)?.name ?? value;
    if (key === "texture") return TEXTURES.find((t) => t.value === value)?.label ?? value;
    if (key === "length") return `${value} pouces`;
    if (key === "color") return `Teinte « ${value} »`;
    if (key === "max_price") return `Jusqu’à ${formatMoney(value, currency)}`;
    if (key === "on_sale") return "En promo";
    return `« ${value} »`;
  };
  const without = (key: string) => {
    const rest = { ...params };
    delete rest[key];
    delete rest.page;
    return `/produits?${new URLSearchParams(rest)}`;
  };

  return (
    <>
      <PageHeader
        title={params.on_sale === "true" ? "Promotions" : "Boutique"}
        count={total}
      />

      <div className="grid items-start gap-6 lg:grid-cols-[16rem_1fr] lg:gap-8">
        <aside aria-label="Filtres" className="lg:sticky lg:top-24">
          <FilterPanel count={active.length}>
            {/* A plain GET form: the URL carries the filters and can be shared. */}
            <form action="/produits" className="card space-y-4 p-5">
              <div>
                <label htmlFor="filtre-q" className="label">
                  Rechercher
                </label>
                <input
                  id="filtre-q"
                  name="q"
                  type="search"
                  autoComplete="off"
                  defaultValue={params.q}
                  key={params.q}
                  placeholder="Perruque, huile…"
                  className="input"
                />
              </div>
              <Select label="Catégorie" name="category" value={params.category}>
                <option value="">Toutes les catégories</option>
                {options.map((category) => (
                  <option key={category.id} value={category.slug}>
                    {category.path}
                  </option>
                ))}
              </Select>
              <Select label="Marque" name="brand" value={params.brand}>
                <option value="">Toutes les marques</option>
                {brands.map((brand) => (
                  <option key={brand.id} value={brand.slug}>
                    {brand.name}
                  </option>
                ))}
              </Select>
              <Select label="Texture" name="texture" value={params.texture}>
                <option value="">Toutes les textures</option>
                {TEXTURES.map((texture) => (
                  <option key={texture.value} value={texture.value}>
                    {texture.label}
                  </option>
                ))}
              </Select>
              <Select label="Longueur" name="length" value={params.length}>
                <option value="">Toutes les longueurs</option>
                {[14, 18, 20, 22, 24, 26].map((length) => (
                  <option key={length} value={length}>
                    {length} pouces
                  </option>
                ))}
              </Select>
              <div>
                <label htmlFor="filtre-teinte" className="label">
                  Teinte ou couleur
                </label>
                <input
                  id="filtre-teinte"
                  name="color"
                  autoComplete="off"
                  defaultValue={params.color}
                  key={params.color}
                  placeholder="Rouge, nude…"
                  className="input"
                />
              </div>
              <div className="grid grid-cols-[1fr_6.5rem] gap-3">
                <div>
                  <label htmlFor="filtre-prix" className="label">
                    Prix maximum
                  </label>
                  <input
                    id="filtre-prix"
                    name="max_price"
                    type="number"
                    inputMode="decimal"
                    min="0"
                    autoComplete="off"
                    defaultValue={params.max_price}
                    key={params.max_price}
                    className="input"
                  />
                </div>
                <Select label="Devise" name="currency" value={currency}>
                  <option value="CAD">CAD</option>
                  <option value="USD">USD</option>
                </Select>
              </div>
              <label className="flex min-h-11 items-center gap-3 text-sm font-semibold">
                <input
                  type="checkbox"
                  name="on_sale"
                  value="true"
                  defaultChecked={params.on_sale === "true"}
                  key={params.on_sale}
                  className="size-5"
                />
                En promo seulement
              </label>
              <SubmitButton className="btn btn-primary w-full">Appliquer les filtres</SubmitButton>
            </form>
          </FilterPanel>
        </aside>

        <section aria-label="Résultats" className="min-w-0">
          {active.length > 0 && (
            <ul className="mb-5 flex flex-wrap items-center gap-2" aria-label="Filtres actifs">
              {active.map((key) => (
                <li key={key}>
                  <Link href={without(key)} className="btn btn-secondary btn-sm !rounded-full">
                    <span className="max-w-48 truncate">{labelFor(key)}</span>
                    <CloseIcon className="size-4" />
                    <span className="sr-only">Retirer ce filtre</span>
                  </Link>
                </li>
              ))}
              <li>
                <Link href="/produits" className="lien px-2 py-2 text-sm">
                  Tout effacer
                </Link>
              </li>
            </ul>
          )}

          {items.length === 0 ? (
            <EmptyState
              title="Aucun produit ne correspond à ces filtres"
              detail="Retirez un filtre ou élargissez votre recherche."
            >
              <Link href="/produits" className="btn btn-primary">
                Voir tous les produits
              </Link>
            </EmptyState>
          ) : (
            <Reveal className="grid grid-cols-2 gap-3 sm:gap-5 xl:grid-cols-3">
              {items.map((product) => (
                <ProductCard key={product.id} product={product} currency={currency} />
              ))}
            </Reveal>
          )}
          <Pagination path="/produits" params={params} total={total} pageSize={PAGE_SIZE} />
        </section>
      </div>
    </>
  );
}
