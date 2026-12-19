import type { Metadata } from "next";

import { SizeGuideForm } from "@/components/admin/size-guide-form";
import { PageHeader } from "@/components/layout/page-header";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { deleteSizeGuide } from "@/features/admin/size-guide-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { getBrands, getCategories } from "@/services/catalog";
import { requirePermission } from "@/services/session";
import { SIZE_SYSTEMS, type StoredSizeGuide } from "@/types/fashion";

export const metadata: Metadata = { title: "Guides des tailles" };

export default async function SizeGuidesPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("catalog.write");
  const { m } = await readParams(searchParams);
  const [result, brands, categories] = await Promise.all([
    api<{ items: StoredSizeGuide[] }>("/admin/size-guides"),
    getBrands(),
    getCategories(),
  ]);
  if (!result.ok) return <Notice code={result.code} />;
  const guides = result.data.items;

  return (
    <>
      <PageHeader title="Guides des tailles">
        <p className="max-w-prose text-muted">
          Un guide par marque et par catégorie, recopié de celui que la marque publie. Un article
          de mode affiche le guide de sa marque pour sa catégorie, ou pour la famille au-dessus.
        </p>
      </PageHeader>
      <Notice code={m} />

      <details className="card mb-6 p-5 sm:p-6" open={guides.length === 0}>
        <summary className="titre-section cursor-pointer">Ajouter un guide</summary>
        <SizeGuideForm brands={brands} categories={categories} />
      </details>

      {guides.length === 0 ? (
        <EmptyState
          title="Aucun guide"
          detail="Sans guide de sa marque, un article n’affiche aucun tableau de tailles."
        />
      ) : (
        <ul className="space-y-4">
          {guides.map((guide) => (
            <li key={guide.id} className="card p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="titre-section break-words">
                    {guide.brand}, {guide.category}
                  </h2>
                  <p className="mt-1 text-sm text-muted">
                    {guide.rows.length} taille{guide.rows.length > 1 ? "s" : ""},{" "}
                    {SIZE_SYSTEMS[guide.size_system]}
                  </p>
                  <p className="mt-1 break-all text-sm text-muted">Source : {guide.source}</p>
                </div>
                <form action={deleteSizeGuide}>
                  <input type="hidden" name="guide_id" value={guide.id} />
                  <ConfirmButton
                    title={`Supprimer le guide ${guide.brand}, ${guide.category} ?`}
                    detail="Ses articles n’afficheront plus ce tableau, sauf un guide de la famille au-dessus."
                  >
                    Supprimer
                  </ConfirmButton>
                </form>
              </div>
              <details className="mt-3">
                <summary className="lien cursor-pointer py-1 text-sm font-semibold">
                  Modifier
                </summary>
                <SizeGuideForm guide={guide} brands={brands} categories={categories} />
              </details>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
