import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { ProductCard } from "@/components/catalog/ProductCard";
import { Reveal } from "@/components/motion/reveal";
import { EmptyState } from "@/components/ui/empty-state";
import { ChevronIcon } from "@/components/ui/icons";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getCategories, searchProducts } from "@/services/catalog";
import { DEPARTMENTS } from "@/types/fashion";

type Props = { params: Promise<{ rayon: string }>; searchParams: SearchParams };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const department = DEPARTMENTS[(await params).rayon];
  return { title: department ? `Mode ${department.title.toLowerCase()}` : "Rayon introuvable" };
}

export default async function DepartmentPage({ params, searchParams }: Props) {
  const department = DEPARTMENTS[(await params).rayon];
  if (!department) notFound();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const [{ items, total }, categories] = await Promise.all([
    searchProducts({ ...department.query, sort: "recent", page_size: "12", currency }),
    getCategories(),
  ]);
  const shop = `/produits?${new URLSearchParams({ ...department.query, currency })}`;
  const families = department.families
    .map((slug) => categories.find((c) => c.slug === slug))
    .filter((family) => family !== undefined)
    .map((family) => ({
      ...family,
      children: categories
        .filter((c) => c.parent_id === family.id)
        .sort((a, b) => a.name.localeCompare(b.name, "fr")),
    }));

  return (
    <>
      <PageHeader title={department.title} count={total}>
        <nav aria-label="Fil d’Ariane">
          <ol className="flex flex-wrap items-center gap-1 text-sm text-white/75">
            <li>
              <Link href="/mode" className="lien">
                Mode
              </Link>
            </li>
            <ChevronIcon className="size-4" />
            <li aria-current="page">{department.title}</li>
          </ol>
        </nav>
      </PageHeader>

      {families.map((family) => (
        <section key={family.id} aria-labelledby={`famille-${family.slug}`} className="mb-8">
          <h2 id={`famille-${family.slug}`} className="titre-section">
            {family.name}
          </h2>
          <ul className="mt-3 flex flex-wrap gap-2">
            <li>
              <Link href={`/produits?category=${family.slug}`} className="btn btn-secondary btn-sm">
                Tout
              </Link>
            </li>
            {family.children.map((child) => (
              <li key={child.id}>
                <Link href={`/produits?category=${child.slug}`} className="btn btn-secondary btn-sm">
                  {child.name}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}

      <section aria-labelledby="nouveautes">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-x-4">
          <h2 id="nouveautes" className="titre-page">
            Nouveautés
          </h2>
          {total > 0 && (
            <Link href={shop} className="lien shrink-0 py-2">
              Tout voir et filtrer par taille ou matière
            </Link>
          )}
        </div>
        {items.length === 0 ? (
          <EmptyState
            title="Aucun article en vente dans ce rayon pour l’instant"
            detail="Les articles arrivent dès que leur fournisseur, leurs tailles et leur livraison au Canada ou aux États-Unis sont vérifiés."
          >
            <Link href="/mode" className="btn btn-primary">
              Voir les autres rayons
            </Link>
          </EmptyState>
        ) : (
          <Reveal className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {items.map((product) => (
              <ProductCard key={product.id} product={product} currency={currency} />
            ))}
          </Reveal>
        )}
      </section>
    </>
  );
}
