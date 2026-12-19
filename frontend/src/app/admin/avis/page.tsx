import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { Stars } from "@/components/product/reviews";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { setReviewVisibility } from "@/features/admin/product-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Avis clients" };

interface Review {
  id: number;
  product: string;
  author: string;
  rating: number;
  comment: string;
  visible: boolean;
  date: string;
}

export default async function ReviewsPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("catalog.write");
  const { m } = await readParams(searchParams);
  const result = await api<{ items: Review[] }>("/admin/reviews");
  if (!result.ok) return <Notice code={result.code} />;
  const reviews = result.data.items;

  return (
    <>
      <PageHeader title="Avis clients" count={reviews.length} />
      <Notice code={m} />
      <p className="mb-5 max-w-prose text-sm text-muted">
        Seuls les clients livrés peuvent écrire un avis. Masquez un avis insultant ou qui contient
        des données personnelles ; le texte d’un client n’est jamais modifié.
      </p>
      {reviews.length === 0 ? (
        <EmptyState
          title="Aucun avis pour l’instant"
          detail="Ils apparaîtront ici dès le premier."
        />
      ) : (
        <ul className="space-y-3">
          {reviews.map((review) => (
            <li key={review.id} className={`card p-5 ${review.visible ? "" : "opacity-70"}`}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold">{review.product}</p>
                  <p className="text-sm text-muted">
                    {review.author}, {review.date}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <Stars rating={review.rating} />
                  {!review.visible && <span className="badge badge-alerte">Masqué</span>}
                  <form action={setReviewVisibility}>
                    <input type="hidden" name="review_id" value={review.id} />
                    <input type="hidden" name="visible" value={review.visible ? "false" : "true"} />
                    <SubmitButton className="btn btn-secondary btn-sm">
                      {review.visible ? "Masquer" : "Afficher"}
                    </SubmitButton>
                  </form>
                </div>
              </div>
              {review.comment && (
                <p className="mt-3 whitespace-pre-line break-words text-sm">{review.comment}</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
