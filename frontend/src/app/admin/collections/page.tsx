import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { COLLECTION_KINDS, type CollectionRow } from "@/types/collections";

export const metadata: Metadata = { title: "Collections" };

export default async function CollectionsAdminPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("catalog.write");
  const { m } = await readParams(searchParams);
  const result = await api<{ items: CollectionRow[] }>("/admin/collections");
  if (!result.ok) return <Notice code={result.code} />;
  const { items } = result.data;

  return (
    <>
      <PageHeader title="Collections et looks">
        <Link href="/admin/collections/nouveau" className="btn btn-or">
          Créer une collection ou un look
        </Link>
      </PageHeader>
      <Notice code={m} />
      {items.length === 0 ? (
        <EmptyState
          title="Aucune collection"
          detail="Réunissez des articles par style ou par saison, ou composez un look que le client achète pièce par pièce."
        />
      ) : (
        <ul className="card divide-y divide-line">
          {items.map((c) => (
            <li key={c.id} className="flex items-center gap-3 px-4 py-2.5">
              <div className="min-w-0 flex-1">
                <h2 className="truncate font-semibold">
                  <Link href={`/admin/collections/${c.id}`} className="hover:underline">
                    {c.title}
                  </Link>
                </h2>
                <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted">
                  <span
                    className={`badge ${c.is_published && c.on_sale ? "badge-succes" : "badge-neutre"}`}
                  >
                    {c.is_published ? (c.on_sale ? "En boutique" : "Publié, mais vide") : "Brouillon"}
                  </span>
                  {COLLECTION_KINDS[c.kind]}, {c.on_sale} article{c.on_sale > 1 ? "s" : ""} en
                  vente sur {c.items}
                </p>
              </div>
              <Link href={`/admin/collections/${c.id}`} className="btn btn-ghost btn-sm hidden shrink-0 sm:inline-flex">
                Modifier <span className="sr-only">{c.title}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
