/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import Link from "next/link";

import { ListTools, PAGE_SIZE, pageOf } from "@/components/admin/list-tools";
import { PageHeader } from "@/components/layout/page-header";
import { ProductStatus } from "@/components/admin/product-status";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { Pagination } from "@/components/ui/pagination";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { AdminProductRow } from "@/types/admin-catalog";
import { PRODUCT_TYPES } from "@/types/catalog";

export const metadata: Metadata = { title: "Produits" };

const STATUSES: [string, string][] = [
  ["", "Tous"],
  ["PUBLISHED", "En vente"],
  ["DRAFT", "Brouillons"],
  ["PENDING_REVIEW", "À vérifier"],
  ["ARCHIVED", "Archivés"],
];

export default async function ProductsAdminPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("catalog.write");
  const params = await readParams(searchParams);
  const result = await api<{ items: AdminProductRow[] }>("/admin/products");
  if (!result.ok) return <Notice code={result.code} />;
  // The menu's "Articles" links open the list on one category (?type=FRAGRANCE...).
  const category = PRODUCT_TYPES[params.type as keyof typeof PRODUCT_TYPES];
  const all = category
    ? result.data.items.filter((p) => p.product_type === params.type)
    : result.data.items;
  const kept = params.status ? all.filter((p) => p.status === params.status) : all;
  const { rows, total } = pageOf(kept, params, (p) => `${p.title} ${p.brand}`);

  return (
    <>
      <PageHeader title={category ?? "Tous les articles"}>
        <Link href="/admin/produits/nouveau" className="btn btn-or">
          Ajouter un produit
        </Link>
      </PageHeader>
      {all.length === 0 ? (
        <EmptyState
          title={category ? `Aucun article dans ${category}` : "Aucun produit"}
          detail="Ajoutez votre premier article, puis ses photos et ses vidéos."
        />
      ) : (
        <>
          <ListTools
            path="/admin/produits"
            params={params}
            total={total}
            placeholder="Titre ou marque"
            filter={{ name: "status", options: STATUSES }}
          />
          {rows.length === 0 ? (
            <p className="card p-4 text-sm text-muted">Aucun produit ne correspond.</p>
          ) : (
            <ul className="card divide-y divide-line">
              {rows.map((p) => (
                <li key={p.id} className="flex items-center gap-3 px-3 py-2 sm:px-4">
                  {p.image ? (
                    <img
                      src={p.image}
                      alt=""
                      width={40}
                      height={48}
                      loading="lazy"
                      className="h-12 w-10 shrink-0 rounded-md object-cover"
                    />
                  ) : (
                    <span
                      className="h-12 w-10 shrink-0 rounded-md border border-dashed border-line"
                      title="Sans photo"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <Link href={`/admin/produits/${p.id}`} className="block truncate font-semibold hover:underline">
                      {p.title}
                    </Link>
                    <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted">
                      <ProductStatus status={p.status} />
                      <span>{p.brand}</span>
                      <span>
                        {p.media_count} {p.media_count > 1 ? "fichiers" : "fichier"}
                      </span>
                    </p>
                  </div>
                  <Link
                    href={`/admin/produits/${p.id}`}
                    className="btn btn-ghost btn-sm hidden shrink-0 sm:inline-flex"
                  >
                    Modifier <span className="sr-only">{p.title}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Pagination path="/admin/produits" params={params} total={total} pageSize={PAGE_SIZE} />
        </>
      )}
    </>
  );
}
