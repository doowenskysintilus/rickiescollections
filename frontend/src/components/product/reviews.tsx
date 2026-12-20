import { useT } from "#i18n";
import Link from "@/components/ui/link";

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
  const t = useT();
  return (
    <span className={`text-or-fonce ${className}`}>
      <span aria-hidden="true">
        {"★".repeat(Math.round(rating))}
        <span className="text-line-fort">{"★".repeat(5 - Math.round(rating))}</span>
      </span>
      <span className="sr-only">{t("{0} sur 5", rating)}</span>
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
  const t = useT();
  const average = reviews.average ? Number(reviews.average) : null;
  return (
    <section aria-labelledby="avis" className="mt-12 scroll-mt-28">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="avis" className="titre-section">
          {t("Avis clients")}
        </h2>
        {average !== null && (
          <p className="flex items-center gap-2 text-sm">
            <Stars rating={average} className="text-lg" />
            <span className="font-semibold">{t("{0} sur 5", (t.locale === "fr" ? reviews.average?.replace(".", ",") : reviews.average) ?? "")}</span>
            <span className="text-muted">{t("({0} avis)", reviews.count)}</span>
          </p>
        )}
      </div>
      <p className="mt-1 text-sm text-muted">
        {t("Seuls les clients dont la commande a été livrée peuvent donner un avis.")}
      </p>
      <div className="mt-4">
        <Notice code={message} />
      </div>

      {reviews.items.length === 0 ? (
        <p className="mt-4 text-sm text-muted">{t("Pas encore d’avis sur ce produit.")}</p>
      ) : (
        <ul className="mt-4 grid gap-3 md:grid-cols-2">
          {reviews.items.map((review, index) => (
            <li key={`${review.author}-${index}`} className="card p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Stars rating={review.rating} />
                <span className="badge badge-succes">{t("Achat vérifié")}</span>
              </div>
              {review.comment && (
                <p className="mt-3 whitespace-pre-line break-words text-sm leading-relaxed">
                  {review.comment}
                </p>
              )}
              <p className="mt-3 text-xs text-muted">
                {t("{0}, le {1}", review.author, new Date(review.date).toLocaleDateString(t.tag, { dateStyle: "long" }))}
              </p>
            </li>
          ))}
        </ul>
      )}

      {reviews.can_review ? (
        <form action={saveReview} className="card mt-6 max-w-2xl space-y-4 p-5 sm:p-6">
          <input type="hidden" name="slug" value={slug} />
          <fieldset>
            <legend className="label">{reviews.mine ? t("Modifier mon avis") : t("Votre note")}</legend>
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
                  {value} {value === 1 ? t("étoile") : t("étoiles")}
                </label>
              ))}
            </div>
          </fieldset>
          <div>
            <label htmlFor="avis-commentaire" className="label">
              {t("Commentaire (facultatif)")}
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
            {t("Votre prénom et l’initiale de votre nom seront affichés avec l’avis.")}
          </p>
          <SubmitButton className="btn btn-primary">{t("Publier mon avis")}</SubmitButton>
        </form>
      ) : (
        !signedIn && (
          <p className="mt-6 text-sm">
            <Link href="/connexion" className="lien">
              {t("Connectez-vous")}
            </Link>{" "}{t("pour donner votre avis sur un produit reçu.")}
          </p>
        )
      )}
    </section>
  );
}
