import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { QuantityField } from "@/components/cart/quantity-field";
import { Price } from "@/components/product/Price";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { setBundleQuantity, setQuantity } from "@/features/cart/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getCart } from "@/services/session";

export const generateMetadata = titled("Mon panier");

export default async function CartPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const params = await readParams(searchParams);
  const cart = await getCart(toCurrency(params.currency));

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title={t("Mon panier")} />
      <Notice code={params.m} />
      {!cart || cart.items.length + cart.bundles.length === 0 ? (
        <EmptyState
          title={t("Votre panier est vide")}
          detail={t("Ajoutez un produit pour le retrouver ici.")}
        >
          <Link href="/produits" className="btn btn-primary">
            {t("Voir la boutique")}
          </Link>
        </EmptyState>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
          <ul className="cascade card divide-y divide-line">
            {cart.items.map((line) => (
              <li key={line.variant_id} className="flex gap-4 p-4 sm:p-5">
                {line.image_url && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={line.image_url}
                    alt={line.title}
                    width={80}
                    height={100}
                    className="h-25 w-20 shrink-0 rounded-control bg-prune-pale object-cover"
                  />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-start justify-between gap-x-4">
                    <div className="min-w-0">
                      <Link
                        href={`/produits/${line.slug}`}
                        className="font-display text-lg font-semibold leading-snug"
                      >
                        {line.title}
                      </Link>
                      <p className="text-sm text-muted">{t.variant(line.name)}</p>
                      <p className="text-sm">
                        <Price
                          price={line.unit_price}
                          compareAt={line.compare_at_price}
                          currency={cart.currency}
                        />
                      </p>
                    </div>
                    <p className="font-bold tabular-nums">
                      <span className="sr-only">{t("Total de la ligne :")}{" "}</span>
                      {t.money(line.line_total, cart.currency)}
                    </p>
                  </div>
                  {!line.available && (
                    <p className="badge badge-danger mt-2">{t("Indisponible")}</p>
                  )}
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <form action={setQuantity}>
                      <input type="hidden" name="variant_id" value={line.variant_id} />
                      <QuantityField
                        id={`quantite-${line.variant_id}`}
                        key={line.quantity}
                        initial={line.quantity}
                      />
                    </form>
                    <form action={setQuantity}>
                      <input type="hidden" name="variant_id" value={line.variant_id} />
                      <input type="hidden" name="quantity" value="0" />
                      <SubmitButton className="btn btn-ghost btn-sm !text-danger">
                        {t("Retirer")}
                      </SubmitButton>
                    </form>
                  </div>
                </div>
              </li>
            ))}
            {cart.bundles.map((line) => (
              <li key={`ensemble-${line.id}`} className="flex gap-4 p-4 sm:p-5">
                {line.image_url && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={line.image_url}
                    alt=""
                    width={80}
                    height={100}
                    className="h-25 w-20 shrink-0 rounded-control bg-prune-pale object-cover"
                  />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-start justify-between gap-x-4">
                    <Link
                      href={`/ensembles/${line.slug}`}
                      className="min-w-0 font-display text-lg font-semibold leading-snug"
                    >
                      {line.title}
                    </Link>
                    <p className="font-bold tabular-nums">
                      <span className="sr-only">{t("Total de la ligne :")}{" "}</span>
                      {t.money(line.line_total, cart.currency)}
                    </p>
                  </div>
                  <ul className="mt-1 text-sm text-muted">
                    {line.contents.map((content) => (
                      <li key={content}>{content}</li>
                    ))}
                  </ul>
                  {line.packaging.length > 0 && (
                    <p className="mt-1 text-sm">{t("Emballage : {0}", line.packaging.join(", "))}</p>
                  )}
                  {line.gift_message && (
                    <p className="mt-1 break-words text-sm">{t("Carte : « {0} »", line.gift_message)}</p>
                  )}
                  <p className="mt-1 text-sm">
                    {line.physical
                      ? t("Un seul colis assemblé.")
                      : t("Articles non assemblés : plusieurs colis et dates de livraison possibles.")}
                  </p>
                  {!line.available && <p className="badge badge-danger mt-2">{t("Indisponible")}</p>}
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <form action={setBundleQuantity}>
                      <input type="hidden" name="line_id" value={line.id} />
                      <QuantityField
                        id={`quantite-ensemble-${line.id}`}
                        key={line.quantity}
                        initial={line.quantity}
                      />
                    </form>
                    <form action={setBundleQuantity}>
                      <input type="hidden" name="line_id" value={line.id} />
                      <input type="hidden" name="quantity" value="0" />
                      <SubmitButton className="btn btn-ghost btn-sm !text-danger">
                        {t("Retirer")}
                      </SubmitButton>
                    </form>
                  </div>
                </div>
              </li>
            ))}
          </ul>

          <section aria-label={t("Récapitulatif")} className="card p-6 lg:sticky lg:top-24">
            <h2 className="titre-section">{t("Récapitulatif")}</h2>
            <p className="mt-4 flex flex-wrap justify-between gap-2 text-lg" aria-live="polite">
              <span>{t("Sous-total :")}</span>
              <strong className="tabular-nums">
                {t.money(cart.subtotal, cart.currency)}
              </strong>
            </p>
            <p className="mt-1 text-sm text-muted">{t("Livraison indiquée à l’étape suivante.")}</p>
            <Link
              href={`/commande?currency=${cart.currency}`}
              className="btn btn-primary mt-5 w-full"
            >
              {t("Passer la commande")}
            </Link>
            <Link href="/produits" className="lien mt-4 block text-center text-sm">
              {t("Continuer mes achats")}
            </Link>
          </section>
        </div>
      )}
    </div>
  );
}
