import type { Metadata } from "next";
import Link from "next/link";

import { BundleCard } from "@/components/bundles/bundle-card";
import { PageHeader } from "@/components/layout/page-header";
import { FilterPanel } from "@/components/catalog/filter-panel";
import { PhotoButtons, PhotoResults, PhotoSearch } from "@/components/catalog/photo-search";
import { ProductCard } from "@/components/catalog/ProductCard";
import { SortSelect } from "@/components/catalog/sort-select";
import { TEXTURES } from "@/components/catalog/strand";
import { Reveal } from "@/components/motion/reveal";
import { EmptyState } from "@/components/ui/empty-state";
import { CloseIcon, SearchIcon } from "@/components/ui/icons";
import { LiveForm } from "@/components/ui/live-form";
import { Pagination } from "@/components/ui/pagination";
import { categoryPath } from "@/lib/categories";
import { formatMoney } from "@/lib/format";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getBrands, getBundles, getCategories, searchProducts } from "@/services/catalog";
import {
  AUDIENCES,
  CONCENTRATIONS,
  FAMILIES,
  INTENSITIES,
  OCCASIONS,
  SEASONS,
} from "@/types/fragrance";
import { FASHION_AUDIENCES, MATERIALS, SIZE_HINTS, isFashion } from "@/types/fashion";

export const metadata: Metadata = { title: "Boutique" };

const PAGE_SIZE = 24;
const FORM = "filtres-boutique";
const SORTS = ["recent", "price_asc", "price_desc", "popular"];
// What a perfume record states: a perfume without the fact is not shown for it.
const SCENT = {
  audience: ["Pour", AUDIENCES],
  family: ["Famille olfactive", FAMILIES],
  concentration: ["Concentration", CONCENTRATIONS],
  intensity: ["Intensité", INTENSITIES],
  occasion: ["Occasion", OCCASIONS],
  season: ["Saison", SEASONS],
} as const;
const VOLUMES = [10, 15, 30, 50, 75, 90, 100, 125, 150, 200];
const FILTERS = [
  "q",
  "category",
  "brand",
  "texture",
  "length",
  "color",
  "audience",
  "family",
  "concentration",
  "intensity",
  "occasion",
  "season",
  "note",
  "volume",
  "gender",
  "size",
  "material",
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
      <select id={`filtre-${name}`} name={name} defaultValue={value} className="input">
        {children}
      </select>
    </div>
  );
}

export default async function CatalogPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  const sort = SORTS.includes(params.sort) ? params.sort : "";
  const active = FILTERS.filter((key) => params[key]);
  const perfume = params.type === "FRAGRANCE";
  // The other filters describe single products: bundles only answer a search by words.
  const wordsOnly = active.length === 1 && active[0] === "q" && (Number(params.page) || 1) === 1;
  const [{ items, total }, bundles, brands, categories] = await Promise.all([
    searchProducts({ ...params, sort, currency }),
    wordsOnly ? getBundles(currency, params.q) : [],
    getBrands(),
    getCategories(),
  ]);

  const options = categories
    .map((category) => ({ ...category, path: categoryPath(category, categories) }))
    .sort((a, b) => a.path.localeCompare(b.path, "fr"));
  let root = categories.find((c) => c.slug === params.category);
  while (root?.parent_id) root = categories.find((c) => c.id === root?.parent_id);
  // Clothes, shoes, bags: sizes and materials instead of hair textures and lengths.
  const fashion =
    isFashion(params.type) ||
    Boolean(params.gender || params.size || params.material) ||
    root?.slug === "mode";
  const kept = perfume || isFashion(params.type) ? params.type : "";

  const labelFor = (key: (typeof FILTERS)[number]) => {
    const value = params[key];
    if (key === "category") return options.find((c) => c.slug === value)?.path ?? value;
    if (key === "brand") return brands.find((b) => b.slug === value)?.name ?? value;
    if (key === "texture") return TEXTURES.find((t) => t.value === value)?.label ?? value;
    if (key === "length") return `${value} pouces`;
    if (key === "color") return `Teinte « ${value} »`;
    if (key === "max_price") return `Jusqu’à ${formatMoney(value, currency)}`;
    if (key === "on_sale") return "En promo";
    if (key === "note") return `Note « ${value} »`;
    if (key === "volume") return `${value} ml`;
    if (key === "gender") return FASHION_AUDIENCES[value as keyof typeof FASHION_AUDIENCES] ?? value;
    if (key === "material") return MATERIALS[value as keyof typeof MATERIALS] ?? value;
    if (key === "size") return `${params.type === "FOOTWEAR" ? "Pointure" : "Taille"} ${value}`;
    if (key in SCENT) {
      const options: Record<string, string> = SCENT[key as keyof typeof SCENT][1];
      return options[value] ?? value;
    }
    return `« ${value} »`;
  };
  const without = (key: string) => {
    const rest = { ...params };
    delete rest[key];
    delete rest.page;
    return `/produits?${new URLSearchParams(rest)}`;
  };

  return (
    <PhotoSearch currency={currency} query={JSON.stringify(params)}>
      <PageHeader
        title={
          params.on_sale === "true"
            ? "Promotions"
            : perfume
              ? "Parfums"
              : fashion
                ? "Mode"
                : "Boutique"
        }
        count={total}
      />

      {/* Outside the panel, so the search stays visible on phones; same form as the filters. */}
      <div role="search" className="mb-6 flex gap-2">
        <label htmlFor="filtre-q" className="sr-only">
          Rechercher
        </label>
        <div className="relative min-w-0 flex-1">
          <input
            id="filtre-q"
            form={FORM}
            name="q"
            type="search"
            maxLength={100}
            autoComplete="off"
            enterKeyHint="search"
            defaultValue={params.q}
            placeholder="Produit, marque, couleur…"
            className="input !pr-24 text-ellipsis"
          />
          <PhotoButtons />
        </div>
        <button
          type="submit"
          form={FORM}
          className="btn btn-primary shrink-0 !px-4"
          aria-label="Rechercher"
        >
          <SearchIcon />
          <span className="hidden sm:inline">Rechercher</span>
        </button>
      </div>

      <div className="group grid items-start gap-6 lg:grid-cols-[16rem_1fr] lg:gap-8">
        <aside aria-label="Filtres" className="lg:sticky lg:top-24">
          <FilterPanel count={active.length}>
            {/* Applied as it changes: the URL carries the filters and can be shared. */}
            <LiveForm
              id={FORM}
              action="/produits"
              // Taller than a laptop screen: it scrolls by itself, below the sticky menu.
              className="card space-y-4 p-5 lg:max-h-[calc(100dvh-7rem)] lg:overflow-y-auto lg:[scrollbar-width:thin]"
            >
              {kept && <input type="hidden" name="type" value={kept} />}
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
              {perfume ? (
                <>
                  {(Object.keys(SCENT) as (keyof typeof SCENT)[]).map((name) => (
                    <Select key={name} label={SCENT[name][0]} name={name} value={params[name]}>
                      <option value="">Tous</option>
                      {Object.entries(SCENT[name][1]).map(([value, text]) => (
                        <option key={value} value={value}>
                          {text}
                        </option>
                      ))}
                    </Select>
                  ))}
                  <div>
                    <label htmlFor="filtre-note" className="label">
                      Note
                    </label>
                    <input
                      id="filtre-note"
                      name="note"
                      autoComplete="off"
                      maxLength={60}
                      defaultValue={params.note}
                      placeholder="Rose, vanille, cèdre…"
                      className="input"
                    />
                  </div>
                  <Select label="Contenance" name="volume" value={params.volume}>
                    <option value="">Toutes</option>
                    {VOLUMES.map((ml) => (
                      <option key={ml} value={ml}>
                        {ml} ml
                      </option>
                    ))}
                  </Select>
                </>
              ) : fashion ? (
                <>
                  <Select label="Pour" name="gender" value={params.gender}>
                    <option value="">Tous</option>
                    {Object.entries(FASHION_AUDIENCES).map(([value, text]) => (
                      <option key={value} value={value}>
                        {text}
                      </option>
                    ))}
                  </Select>
                  <div>
                    <label htmlFor="filtre-taille" className="label">
                      {params.type === "FOOTWEAR" ? "Pointure" : "Taille ou pointure"}
                    </label>
                    <input
                      id="filtre-taille"
                      name="size"
                      list="tailles"
                      autoComplete="off"
                      maxLength={20}
                      defaultValue={params.size}
                      placeholder={params.type === "FOOTWEAR" ? "38, 42…" : "M, 38…"}
                      className="input"
                    />
                    <datalist id="tailles">
                      {SIZE_HINTS.map((size) => (
                        <option key={size} value={size} />
                      ))}
                    </datalist>
                  </div>
                  <Select label="Matière" name="material" value={params.material}>
                    <option value="">Toutes les matières</option>
                    {Object.entries(MATERIALS).map(([value, text]) => (
                      <option key={value} value={value}>
                        {text}
                      </option>
                    ))}
                  </Select>
                  <div>
                    <label htmlFor="filtre-teinte" className="label">
                      Couleur
                    </label>
                    <input
                      id="filtre-teinte"
                      name="color"
                      autoComplete="off"
                      maxLength={60}
                      defaultValue={params.color}
                      placeholder="Noir, beige…"
                      className="input"
                    />
                  </div>
                </>
              ) : (
                <>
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
                      maxLength={60}
                      defaultValue={params.color}
                      placeholder="Rouge, nude…"
                      className="input"
                    />
                  </div>
                </>
              )}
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
                    max="9999999"
                    step="0.01"
                    autoComplete="off"
                    defaultValue={params.max_price}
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
                  className="size-5"
                />
                En promo seulement
              </label>
              {/* On phones the open panel hides the results: this closes it. */}
              <button type="submit" className="btn btn-primary w-full lg:hidden">
                {total > 0 ? `Voir les résultats (${total})` : "Aucun résultat"}
              </button>
            </LiveForm>
          </FilterPanel>
        </aside>

        <section
          aria-label="Résultats"
          className="min-w-0 transition-opacity group-has-[form[aria-busy=true]]:opacity-60"
        >
          <PhotoResults>
            <p role="status" className="sr-only">
              {total} {total > 1 ? "résultats" : "résultat"}
            </p>
            <div className="mb-5 flex justify-end">
              <SortSelect form={FORM} value={sort} searching={Boolean(params.q)} />
            </div>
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
                  <Link
                    href={kept ? `/produits?type=${kept}` : "/produits"}
                    className="lien px-2 py-2 text-sm"
                  >
                    Tout effacer
                  </Link>
                </li>
              </ul>
            )}

            {bundles.length > 0 && (
              <section aria-labelledby="ensembles-trouves" className="mb-8">
                <h2 id="ensembles-trouves" className="titre-section mb-4">
                  Ensembles
                </h2>
                <ul className="grid gap-3 sm:grid-cols-2 sm:gap-5 xl:grid-cols-3">
                  {bundles.map((bundle) => (
                    <li key={bundle.id}>
                      <BundleCard bundle={bundle} currency={currency} />
                    </li>
                  ))}
                </ul>
                {items.length > 0 && <h2 className="titre-section mt-8">Articles</h2>}
              </section>
            )}

            {items.length === 0 && bundles.length > 0 ? null : items.length === 0 ? (
              <EmptyState
                title="Aucun produit ne correspond à ces filtres"
                detail="Retirez un filtre ou élargissez votre recherche."
              >
                <Link href="/produits" className="btn btn-primary">
                  Voir tous les produits
                </Link>
              </EmptyState>
            ) : (
              // Keyed: cards still waiting to scroll in would stay hidden when the list shortens.
              <Reveal
                key={items.map((product) => product.id).join()}
                className="grid grid-cols-2 gap-3 sm:gap-5 xl:grid-cols-3"
              >
                {items.map((product) => (
                  <ProductCard key={product.id} product={product} currency={currency} />
                ))}
              </Reveal>
            )}
            <Pagination path="/produits" params={params} total={total} pageSize={PAGE_SIZE} />
          </PhotoResults>
        </section>
      </div>
    </PhotoSearch>
  );
}
