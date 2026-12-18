import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { BUNDLE_STATUS, BUNDLE_TYPES, type BundleRow } from "@/types/bundles";

export const metadata: Metadata = { title: "Ensembles" };

export default async function BundlesAdminPage() {
  await requirePermission("catalog.write");
  const result = await api<{ items: BundleRow[] }>("/admin/bundles");
  if (!result.ok) return <Notice code={result.code} />;
  const { items } = result.data;

  return (
    <>
      <PageHeader title="Ensembles">
        <Link href="/admin/ensembles/nouveau" className="btn btn-or">
          Créer un ensemble
        </Link>
      </PageHeader>
      {items.length === 0 ? (
        <EmptyState
          title="Aucun ensemble"
          detail="Réunissez des articles déjà en vente, fixez un prix, puis vérifiez la marge avant l’activation."
        />
      ) : (
        <ul className="cascade space-y-3">
          {items.map((b) => (
            <li key={b.id} className="card flex flex-wrap items-center gap-4 p-4">
              <div className="min-w-0 flex-1 basis-64">
                <h2 className="font-semibold">{b.title}</h2>
                <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted">
                  <span
                    className={`badge ${b.status === "ACTIVE" && !b.gaps.length ? "badge-succes" : "badge-neutre"}`}
                  >
                    {BUNDLE_STATUS[b.status]}
                  </span>
                  {BUNDLE_TYPES[b.bundle_type]}, {b.items} {b.items > 1 ? "articles" : "article"},{" "}
                  {b.physical ? "un colis assemblé" : "colis séparés"}
                </p>
                {b.gaps.length > 0 && (
                  <p className="mt-1 text-sm text-danger">
                    {b.status === "ACTIVE" && "Retiré de la boutique. "}
                    {b.gaps[0]}
                    {b.gaps.length > 1 && ` (et ${b.gaps.length - 1} autre)`}
                  </p>
                )}
              </div>
              <Link href={`/admin/ensembles/${b.id}`} className="btn btn-secondary btn-sm">
                Modifier <span className="sr-only">{b.title}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
