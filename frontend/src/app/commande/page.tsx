import Link from "@/components/ui/link";
import { cookies } from "next/headers";

import { AddressFields } from "@/components/account/address-fields";
import { GuestCheckout } from "@/components/account/guest-checkout";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { startCheckout } from "@/features/checkout/actions";
import { getT, go, titled } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { REFERRAL } from "@/lib/seller";
import { api } from "@/services/api";
import { getCart, getMe } from "@/services/session";
import type { Profile, SavedAddress } from "@/types/shop";

export const generateMetadata = titled("Passer la commande");

const CHOICE =
  "block min-h-11 max-w-full rounded-control border border-line-fort px-3.5 py-2.5 text-sm transition-colors hover:border-ebene aria-[current=true]:border-prune aria-[current=true]:bg-prune-pale";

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
  const t = await getT();
  const me = await getMe();
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  if (!me || (me.guest && params.courriel === "modifier")) {
    const waiting = await getCart(currency);
    if (!waiting || waiting.items.length + waiting.bundles.length === 0) return go("/panier");
    return (
      <div className="mx-auto max-w-4xl">
        <PageHeader title={t("Passer la commande")} />
        <Notice code={params.m} />
        <GuestCheckout currency={currency} email={me?.email} />
      </div>
    );
  }
  const [cart, config, profile, book] = await Promise.all([
    getCart(currency),
    api<Config>("/checkout/config"),
    api<Profile>("/account/profile"),
    api<{ items: SavedAddress[] }>("/account/addresses"),
  ]);
  if (!cart || cart.items.length + cart.bundles.length === 0) return go("/panier");
  if (!config.ok) return <Notice code={config.code} />;
  const shipping = config.data.shipping[currency];
  const total = (Number(cart.subtotal) + Number(shipping)).toFixed(2);
  const ready =
    config.data.available && [...cart.items, ...cart.bundles].every((line) => line.available);
  const referrer = await referrerName();
  const addresses = book.ok ? book.data.items : [];
  // The last one used unless another is chosen; "nouvelle" matches none.
  const saved = params.adresse
    ? addresses.find((a) => String(a.id) === params.adresse)
    : addresses[0];
  const choose = (adresse: string) => `/commande?${new URLSearchParams({ currency, adresse })}`;
  const name = profile.ok
    ? `${profile.data.first_name} ${profile.data.last_name}`.trim()
    : undefined;

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title={t("Passer la commande")} />
      <Notice code={params.m} />
      {referrer && (
        <p className="card mb-6 p-4 text-sm">
          {t("Achat par le lien de")}{" "}<strong>{referrer}</strong>{" "}{t(": cette personne touche une commission sur cette commande, sans frais de plus pour vous.")}
        </p>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
        <form action={startCheckout} className="card p-5 sm:p-6">
          {me.guest && (
            <p className="mb-5 break-words rounded-control bg-canvas px-4 py-3 text-sm">
              {t("La confirmation sera envoyée à")}{" "}<strong>{me.email}</strong>.{" "}
              <Link href={`/commande?currency=${currency}&courriel=modifier`} className="lien">
                {t("Modifier le courriel")}
              </Link>
            </p>
          )}
          <h2 className="titre-section">{t("Adresse de livraison")}</h2>
          <input type="hidden" name="currency" value={currency} />
          <input type="hidden" name="request_key" value={crypto.randomUUID()} />
          {addresses.length > 0 && (
            <nav aria-label={t("Vos adresses enregistrées")} className="mt-4">
              <ul className="flex flex-wrap gap-2">
                {addresses.map((a) => (
                  <li key={a.id} className="max-w-full">
                    <Link
                      href={choose(String(a.id))}
                      replace
                      scroll={false}
                      aria-current={a === saved ? "true" : undefined}
                      className={CHOICE}
                    >
                      <span className="block truncate font-semibold">{a.line1}</span>
                      <span className="block truncate text-muted">
                        {a.name}, {a.city}
                      </span>
                    </Link>
                  </li>
                ))}
                <li>
                  <Link
                    href={choose("nouvelle")}
                    replace
                    scroll={false}
                    aria-current={saved ? undefined : "true"}
                    className={CHOICE}
                  >
                    <span className="font-semibold">{t("Nouvelle adresse")}</span>
                  </Link>
                </li>
              </ul>
            </nav>
          )}
          {/* Keyed: choosing another address fills the fields again. */}
          <div key={saved?.id ?? "nouvelle"}>
            <input type="hidden" name="adresse" value={saved?.id ?? "nouvelle"} />
            <AddressFields address={saved ?? { name }} />
            {!me.guest && (
              <label className="mt-4 flex min-h-11 items-center gap-3 text-sm font-semibold">
                <input
                  type="checkbox"
                  name="save_address"
                  value="true"
                  defaultChecked={Boolean(saved)}
                  className="size-5 shrink-0"
                />
                {t("Enregistrer cette adresse pour mes prochaines commandes")}
              </label>
            )}
          </div>
          <SubmitButton className="btn btn-primary mt-6 w-full" disabled={!ready}>
            {t("Payer {0}", t.money(total, currency))}
          </SubmitButton>
          <p className="mt-3 text-sm text-muted">
            {config.data.available
              ? t("Vous saisirez votre carte sur la page sécurisée de Stripe.")
              : t("Le paiement n’est pas encore configuré sur cette boutique.")}
          </p>
          <p className="mt-2 text-sm text-muted">
            {t("À lire avant de payer : les")}{" "}
            <Link href="/conditions" className="lien">{t("conditions générales")}</Link>{" "}{t("et la politique de")}{" "}
            <Link href="/retours" className="lien">{t("retours")}</Link>.
          </p>
        </form>

        <section aria-label={t("Récapitulatif")} className="card p-6 lg:sticky lg:top-24">
          <h2 className="titre-section">{t("Récapitulatif")}</h2>
          <ul className="mt-4 space-y-2 text-sm">
            {cart.items.map((line) => (
              <li key={line.variant_id} className="flex justify-between gap-3">
                <span className="min-w-0">
                  {line.quantity} × {line.title}
                  {!line.available && <span className="text-danger">{" "}{t("(indisponible)")}</span>}
                </span>
                <span className="tabular-nums">{t.money(line.line_total, currency)}</span>
              </li>
            ))}
            {cart.bundles.map((line) => (
              <li key={`ensemble-${line.id}`} className="flex justify-between gap-3">
                <span className="min-w-0">
                  {line.quantity} × {line.title}
                  {!line.available && <span className="text-danger">{" "}{t("(indisponible)")}</span>}
                  <span className="block text-muted">
                    {line.physical
                      ? t("Un seul colis assemblé")
                      : t("Plusieurs colis et dates de livraison possibles")}
                  </span>
                </span>
                <span className="tabular-nums">{t.money(line.line_total, currency)}</span>
              </li>
            ))}
          </ul>
          <dl className="mt-4 space-y-1 border-t border-line pt-4">
            <div className="flex justify-between gap-3">
              <dt>{t("Livraison")}</dt>
              <dd className="tabular-nums">{t.money(shipping, currency)}</dd>
            </div>
            <div className="flex justify-between gap-3 text-lg font-bold">
              <dt>{t("Total")}</dt>
              <dd className="tabular-nums">{t.money(total, currency)}</dd>
            </div>
          </dl>
          <p className="mt-3 text-sm text-muted">
            {t("Devise :")}{" "}
            <Link href={`/commande?currency=${currency === "CAD" ? "USD" : "CAD"}`} className="lien">
              {t("payer en {0}", currency === "CAD" ? "USD" : "CAD")}
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}
