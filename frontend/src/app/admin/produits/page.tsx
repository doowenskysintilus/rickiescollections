/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { ProductStatus } from "@/components/admin/product-status";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { AdminProductRow } from "@/types/admin-catalog";

export const metadata: Metadata = { title: "Produits" };

export default async function ProductsAdminPage() {
  await requirePermission("catalog.write");
  const result = await api<{ items: AdminProductRow[] }>("/admin/products");
  if (!result.ok) return <Notice code={result.code} />;
  const { items } = result.data;

  return (
    <>
      <PageHeader title="Produits">
        <Link href="/admin/produits/nouveau" className="btn btn-or">
          Ajouter un produit
        </Link>
      </PageHeader>
      {items.length === 0 ? (
        <EmptyState
          title="Aucun produit"
          detail="Ajoutez votre premier article, puis ses photos et ses vidéos."
        />
      ) : (
        <ul className="cascade space-y-3">
          {items.map((p) => (
            <li key={p.id} className="card flex items-center gap-4 p-3 sm:p-4">
              {p.image ? (
                <img
                  src={p.image}
                  alt=""
                  width={64}
                  height={80}
                  loading="lazy"
                  className="h-20 w-16 shrink-0 rounded-control object-cover"
                />
              ) : (
                <span className="grid h-20 w-16 shrink-0 place-items-center rounded-control border border-dashed border-line text-center text-xs text-muted">
                  Sans photo
                </span>
              )}
              <div className="min-w-0 flex-1">
                <h2 className="truncate font-semibold">{p.title}</h2>
                <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted">
                  <ProductStatus status={p.status} />
                  <span>{p.brand}</span>
                  <span>
                    {p.media_count} {p.media_count > 1 ? "fichiers" : "fichier"}
                  </span>
                </p>
              </div>
              <Link href={`/admin/produits/${p.id}`} className="btn btn-secondary btn-sm shrink-0">
                Modifier <span className="sr-only">{p.title}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
