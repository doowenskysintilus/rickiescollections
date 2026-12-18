import type { Metadata } from "next";
import Link from "next/link";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { startCheckout } from "@/features/checkout/actions";
import { formatMoney } from "@/lib/format";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { REFERRAL } from "@/lib/seller";
import { api } from "@/services/api";
import { getCart, requireUser } from "@/services/session";
import type { Profile } from "@/types/shop";

export const metadata: Metadata = { title: "Passer la commande" };

interface Config {
  available: boolean;
  shipping: Record<string, string>;
}

// The seller who will be credited, if the visit came through someone else's link.
async function referrerName(): Promise<string | null> {
  const slug = (await cookies()).get(REFERRAL)?.value;
  if (!slug) return null;
  const [seller, mine] = await Promise.all([
    api<{ display_name: string }>(`/sellers/${encodeURIComponent(slug)}`),
    api<{ seller: { slug: string } | null }>("/account/seller"),
  ]);
  if (!seller.ok || (mine.ok && mine.data.seller?.slug === slug)) return null;
  return seller.data.display_name;
}

export default async function CheckoutPage({ searchParams }: { searchParams: SearchParams }) {
  await requireUser();
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  const [cart, config, profile] = await Promise.all([
    getCart(currency),
    api<Config>("/checkout/config"),
    api<Profile>("/account/profile"),
  ]);
  if (!cart || cart.items.length + cart.bundles.length === 0) redirect("/panier");
  if (!config.ok) return <Notice code={config.code} />;
  const shipping = config.data.shipping[currency];
  const total = (Number(cart.subtotal) + Number(shipping)).toFixed(2);
  const ready =
    config.data.available && [...cart.items, ...cart.bundles].every((line) => line.available);
  const referrer = await referrerName();
  const name = profile.ok
    ? `${profile.data.first_name} ${profile.data.last_name}`.trim()
    : undefined;

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Passer la commande" />
      <Notice code={params.m} />
      {referrer && (
        <p className="card mb-6 p-4 text-sm">
          Achat par le lien de <strong>{referrer}</strong> : cette personne touche une commission
          sur cette commande, sans frais de plus pour vous.
        </p>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
        <form action={startCheckout} className="card p-5 sm:p-6">
          <h2 className="titre-section">Adresse de livraison</h2>
          <input type="hidden" name="currency" value={currency} />
          <input type="hidden" name="request_key" value={crypto.randomUUID()} />
          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <Field
                label="Nom complet"
                name="name"
                autoComplete="name"
                defaultValue={name}
                required
                minLength={2}
              />
            </div>
            <div className="sm:col-span-2">
              <Field label="Adresse" name="line1" autoComplete="address-line1" required />
            </div>
            <div className="sm:col-span-2">
              <Field
                label="Appartement, bureau (facultatif)"
                name="line2"
                autoComplete="address-line2"
              />
            </div>
            <Field label="Ville" name="city" autoComplete="address-level2" required />
            <Field
              label="Province ou État"
              name="region"
              autoComplete="address-level1"
              required
              minLength={2}
            />
            <Field label="Code postal" name="postal_code" autoComplete="postal-code" required />
            <div>
              <label htmlFor="champ-pays" className="label">
                Pays
              </label>
              <select id="champ-pays" name="country" className="input" autoComplete="country">
                <option value="CA">Canada</option>
                <option value="US">États-Unis</option>
              </select>
            </div>
            <Field label="Téléphone (facultatif)" name="phone" type="tel" autoComplete="tel" />
          </div>
          <SubmitButton className="btn btn-primary mt-6 w-full" disabled={!ready}>
            {`Payer ${formatMoney(total, currency)}`}
          </SubmitButton>
          <p className="mt-3 text-sm text-muted">
            {config.data.available
              ? "Vous saisirez votre carte sur la page sécurisée de Stripe."
              : "Le paiement n’est pas encore configuré sur cette boutique."}
          </p>
          <p className="mt-2 text-sm text-muted">
            À lire avant de payer : les{" "}
            <Link href="/conditions" className="lien">conditions générales</Link> et la politique de{" "}
            <Link href="/retours" className="lien">retours</Link>.
          </p>
        </form>

        <section aria-label="Récapitulatif" className="card p-6 lg:sticky lg:top-24">
          <h2 className="titre-section">Récapitulatif</h2>
          <ul className="mt-4 space-y-2 text-sm">
            {cart.items.map((line) => (
              <li key={line.variant_id} className="flex justify-between gap-3">
                <span className="min-w-0">
                  {line.quantity} × {line.title}
                  {!line.available && <span className="text-danger"> (indisponible)</span>}
                </span>
                <span className="tabular-nums">{formatMoney(line.line_total, currency)}</span>
              </li>
            ))}
            {cart.bundles.map((line) => (
              <li key={`ensemble-${line.id}`} className="flex justify-between gap-3">
                <span className="min-w-0">
                  {line.quantity} × {line.title}
                  {!line.available && <span className="text-danger"> (indisponible)</span>}
                  <span className="block text-muted">
                    {line.physical
                      ? "Un seul colis assemblé"
                      : "Plusieurs colis et dates de livraison possibles"}
                  </span>
                </span>
                <span className="tabular-nums">{formatMoney(line.line_total, currency)}</span>
              </li>
            ))}
          </ul>
          <dl className="mt-4 space-y-1 border-t border-line pt-4">
            <div className="flex justify-between gap-3">
              <dt>Livraison</dt>
              <dd className="tabular-nums">{formatMoney(shipping, currency)}</dd>
            </div>
            <div className="flex justify-between gap-3 text-lg font-bold">
              <dt>Total</dt>
              <dd className="tabular-nums">{formatMoney(total, currency)}</dd>
            </div>
          </dl>
          <p className="mt-3 text-sm text-muted">
            Devise :{" "}
            <Link href={`/commande?currency=${currency === "CAD" ? "USD" : "CAD"}`} className="lien">
              payer en {currency === "CAD" ? "USD" : "CAD"}
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}
