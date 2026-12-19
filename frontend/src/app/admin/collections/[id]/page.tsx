import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { CollectionForm } from "@/components/admin/collection-form";
import { PageHeader } from "@/components/layout/page-header";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { deleteCollection, setCollectionPublished } from "@/features/admin/collection-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { COLLECTION_KINDS, type ProductChoice, type StoredCollection } from "@/types/collections";

export const metadata: Metadata = { title: "Collection" };

export default async function EditCollectionPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  const me = await requirePermission("catalog.write");
  const id = Number((await params).id);
  if (!Number.isInteger(id)) notFound();
  const { m } = await readParams(searchParams);
  const [result, products] = await Promise.all([
    api<StoredCollection>(`/admin/collections/${id}`),
    api<{ items: ProductChoice[] }>("/admin/products"),
  ]);
  if (result.status === 404) notFound();
  if (!result.ok || !products.ok) return <Notice code={result.code || products.code} />;
  // The form sends the draft back as is: the API refuses any other field.
  const { id: _, is_published, items, ...rest } = result.data;
  const draft = { ...rest, items: items.map(({ product_id, label }) => ({ product_id, label })) };
  const shown = items.filter((item) => item.status === "PUBLISHED").length;
  const kind = COLLECTION_KINDS[draft.kind].toLowerCase();

  return (
    <>
      <PageHeader title={draft.title}>
        <Link href="/admin/collections" className="lien inline-block py-1 text-sm">
          Toutes les collections et les looks
        </Link>
      </PageHeader>
      <Notice code={m} />

      <section className="card mb-6 p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p>
              {COLLECTION_KINDS[draft.kind]} :{" "}
              <span className={`badge ${is_published && shown ? "badge-succes" : "badge-neutre"}`}>
                {is_published ? (shown ? "En boutique" : "Publié, mais vide") : "Brouillon"}
              </span>
            </p>
            <p className="mt-1 text-sm text-muted">
              {shown} article{shown > 1 ? "s" : ""} visible{shown > 1 ? "s" : ""} sur {items.length}
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            {is_published && shown > 0 && (
              <Link href={`/collections/${draft.slug}`} className="btn btn-ghost btn-sm">
                Voir dans la boutique
              </Link>
            )}
            {me.permissions.includes("catalog.publish") && (
              <form action={setCollectionPublished}>
                <input type="hidden" name="id" value={id} />
                <input type="hidden" name="active" value={String(!is_published)} />
                <SubmitButton
                  className={`btn btn-sm ${is_published ? "btn-danger" : "btn-primary"}`}
                  disabled={!is_published && shown === 0}
                >
                  {is_published ? "Retirer de la boutique" : "Publier"}
                </SubmitButton>
              </form>
            )}
            <form action={deleteCollection}>
              <input type="hidden" name="id" value={id} />
              <ConfirmButton
                title={`Supprimer ${draft.title} ?`}
                detail={`Les articles restent en vente ; seul ce ${kind} disparaît.`}
              >
                Supprimer
              </ConfirmButton>
            </form>
          </div>
        </div>
        {!is_published && shown === 0 && (
          <p className="mt-3 text-sm text-muted">
            Pour publier, ajoutez au moins un article publié.
          </p>
        )}
      </section>

      <CollectionForm
        key={JSON.stringify(draft)}
        id={id}
        initial={draft}
        products={products.data.items}
      />
    </>
  );
}
