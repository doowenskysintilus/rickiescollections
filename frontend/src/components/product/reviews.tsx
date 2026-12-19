import Link from "next/link";

import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveReview } from "@/features/catalog/shopper-actions";

export interface Reviews {
  count: number;
  average: string | null;
  items: { rating: number; comment: string; author: string; date: string }[];
  can_review: boolean;
  mine: { rating: number; comment: string } | null;
}

export function Stars({ rating, className = "" }: { rating: number; className?: string }) {
  return (
    <span className={`text-or-fonce ${className}`}>
      <span aria-hidden="true">
        {"★".repeat(Math.round(rating))}
        <span className="text-line-fort">{"★".repeat(5 - Math.round(rating))}</span>
      </span>
      <span className="sr-only">{`${rating} sur 5`}</span>
    </span>
  );
}

export function ReviewSection({
  slug,
  reviews,
  signedIn,
  message,
}: {
  slug: string;
  reviews: Reviews;
  signedIn: boolean;
  message?: string;
}) {
  const average = reviews.average ? Number(reviews.average) : null;
  return (
    <section aria-labelledby="avis" className="mt-12 scroll-mt-28">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="avis" className="titre-section">
          Avis clients
        </h2>
        {average !== null && (
          <p className="flex items-center gap-2 text-sm">
            <Stars rating={average} className="text-lg" />
            <span className="font-semibold">{reviews.average?.replace(".", ",")} sur 5</span>
            <span className="text-muted">({reviews.count} avis)</span>
          </p>
        )}
      </div>
      <p className="mt-1 text-sm text-muted">
        Seuls les clients dont la commande a été livrée peuvent donner un avis.
      </p>
      <div className="mt-4">
        <Notice code={message} />
      </div>

      {reviews.items.length === 0 ? (
        <p className="mt-4 text-sm text-muted">Pas encore d’avis sur ce produit.</p>
      ) : (
        <ul className="mt-4 grid gap-3 md:grid-cols-2">
          {reviews.items.map((review, index) => (
            <li key={`${review.author}-${index}`} className="card p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Stars rating={review.rating} />
                <span className="badge badge-succes">Achat vérifié</span>
              </div>
              {review.comment && (
                <p className="mt-3 whitespace-pre-line break-words text-sm leading-relaxed">
                  {review.comment}
                </p>
              )}
              <p className="mt-3 text-xs text-muted">
                {review.author}, le{" "}
                {new Date(review.date).toLocaleDateString("fr-CA", { dateStyle: "long" })}
              </p>
            </li>
          ))}
        </ul>
      )}

      {reviews.can_review ? (
        <form action={saveReview} className="card mt-6 max-w-2xl space-y-4 p-5 sm:p-6">
          <input type="hidden" name="slug" value={slug} />
          <fieldset>
            <legend className="label">{reviews.mine ? "Modifier mon avis" : "Votre note"}</legend>
            <div className="flex flex-wrap gap-2">
              {[1, 2, 3, 4, 5].map((value) => (
                <label
                  key={value}
                  className="flex min-h-11 cursor-pointer items-center gap-2 rounded-control border border-line px-3 text-sm has-[:checked]:border-ebene has-[:checked]:font-semibold"
                >
                  <input
                    type="radio"
                    name="rating"
                    value={value}
                    required
                    defaultChecked={reviews.mine?.rating === value}
                  />
                  {value} {value === 1 ? "étoile" : "étoiles"}
                </label>
              ))}
            </div>
          </fieldset>
          <div>
            <label htmlFor="avis-commentaire" className="label">
              Commentaire (facultatif)
            </label>
            <textarea
              id="avis-commentaire"
              name="comment"
              rows={4}
              maxLength={2000}
              defaultValue={reviews.mine?.comment ?? ""}
              className="input"
            />
          </div>
          <p className="text-sm text-muted">
            Votre prénom et l’initiale de votre nom seront affichés avec l’avis.
          </p>
          <SubmitButton className="btn btn-primary">Publier mon avis</SubmitButton>
        </form>
      ) : (
        !signedIn && (
          <p className="mt-6 text-sm">
            <Link href="/connexion" className="lien">
              Connectez-vous
            </Link>{" "}
            pour donner votre avis sur un produit reçu.
          </p>
        )
      )}
    </section>
  );
}
