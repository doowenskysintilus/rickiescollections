import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { setCommission } from "@/features/seller/actions";
import { saveSettings } from "@/features/settings/actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Paramètres" };

interface Settings {
  payment_fee_percent: string;
  payment_fee_fixed: string;
  min_margin_percent: string;
  shipping_flat_cad: string;
  shipping_flat_usd: string;
  automatic_tax: boolean;
  exchange_rate_source: "manual" | "bank_of_canada";
  payment_methods: string[];
  commission_percent: string;
}

// Immediate payments only: the order is confirmed when the customer leaves Stripe's page.
const METHODS: [string, string, string][] = [
  [
    "card",
    "Carte bancaire",
    "Visa, Mastercard, Amex, avec Apple Pay et Google Pay.",
  ],
  ["klarna", "Klarna", "Paiement en plusieurs fois ou différé (CAD et USD)."],
  ["afterpay_clearpay", "Afterpay", "Paiement en 4 fois (CAD et USD)."],
  ["affirm", "Affirm", "Paiement échelonné, Canada et États-Unis."],
];

function Section({
  title,
  detail,
  children,
}: {
  title: string;
  detail: string;
  children: React.ReactNode;
}) {
  return (
    <fieldset className="grid gap-5 py-6 first:pt-0 md:grid-cols-[14rem_minmax(0,1fr)] md:gap-8">
      <legend className="sr-only">{title}</legend>
      <div aria-hidden="true">
        <h2 className="font-semibold">{title}</h2>
        <p className="mt-1 text-sm text-muted">{detail}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">{children}</div>
    </fieldset>
  );
}

export default async function SettingsPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const me = await requirePermission("settings.manage");
  const { m } = await readParams(searchParams);
  const result = await api<Settings>("/admin/settings");
  if (!result.ok) return <Notice code={result.code} />;
  const s = result.data;
  const number = {
    inputMode: "decimal" as const,
    autoComplete: "off",
    required: true,
  };

  return (
    <>
      <PageHeader title="Paramètres" />
      <Notice code={m} />

      <form
        action={saveSettings}
        className="card p-5 sm:p-6"
        key={JSON.stringify(s)}
      >
        {/* A wrapper: Next adds hidden inputs at the top of the form, which breaks :first. */}
        <div className="divide-y divide-line">
          <Section
            title="Ventes"
            detail="Servent au calcul des prix conseillés, des rabais permis et des marges."
          >
            <Field
              name="payment_fee_percent"
              label="Frais de paiement (%)"
              hint="Pourcentage prélevé par Stripe sur chaque paiement."
              defaultValue={s.payment_fee_percent}
              {...number}
            />
            <Field
              name="payment_fee_fixed"
              label="Frais fixes par paiement ($)"
              defaultValue={s.payment_fee_fixed}
              {...number}
            />
            <Field
              name="min_margin_percent"
              label="Marge minimale (%)"
              hint="Aucun rabais ne peut descendre sous cette part du prix."
              defaultValue={s.min_margin_percent}
              {...number}
            />
          </Section>

          <Section
            title="Paiement"
            detail="Chaque moyen doit aussi être activé dans votre tableau de bord Stripe, sinon le paiement échoue."
          >
            <div className="grid gap-3 sm:col-span-2 sm:grid-cols-2">
              {METHODS.map(([value, label, detail]) => (
                <label
                  key={value}
                  className="flex cursor-pointer items-start gap-3 rounded-control border border-line p-3 transition-colors hover:border-prune has-[:checked]:border-prune has-[:checked]:bg-prune-pale"
                >
                  <input
                    type="checkbox"
                    name="payment_methods"
                    value={value}
                    defaultChecked={s.payment_methods.includes(value)}
                    className="mt-0.5 size-5 shrink-0 accent-prune"
                  />
                  <span>
                    <span className="block font-semibold">{label}</span>
                    <span className="block text-sm text-muted">{detail}</span>
                  </span>
                </label>
              ))}
            </div>
            <label className="flex cursor-pointer items-start gap-3 sm:col-span-2">
              <input
                type="checkbox"
                name="automatic_tax"
                defaultChecked={s.automatic_tax}
                className="mt-0.5 size-5 shrink-0 accent-prune"
              />
              <span>
                <span className="block font-semibold">
                  Taxes calculées par Stripe
                </span>
                <span className="block text-sm text-muted">
                  Ajoutées au prix selon l’adresse de livraison, là où la
                  boutique est inscrite (Stripe › Taxes). Décoché : aucune taxe
                  n’est facturée.
                </span>
              </span>
            </label>
          </Section>

          <Section
            title="Livraison"
            detail="Forfait ajouté à chaque commande ; 0 pour l’offrir."
          >
            <Field
              name="shipping_flat_cad"
              label="Forfait en CAD"
              defaultValue={s.shipping_flat_cad}
              {...number}
            />
            <Field
              name="shipping_flat_usd"
              label="Forfait en USD"
              defaultValue={s.shipping_flat_usd}
              {...number}
            />
          </Section>

          <Section
            title="Devises"
            detail="D’où viennent les taux qui convertissent les coûts."
          >
            <div className="grid gap-2 sm:col-span-2">
              {(
                [
                  [
                    "manual",
                    "Saisis à la main",
                    "Vous les tapez dans Prix et promos › Prix.",
                  ],
                  [
                    "bank_of_canada",
                    "Banque du Canada",
                    "Lus chaque jour automatiquement.",
                  ],
                ] as const
              ).map(([value, label, detail]) => (
                <label
                  key={value}
                  className="flex cursor-pointer items-start gap-3"
                >
                  <input
                    type="radio"
                    name="exchange_rate_source"
                    value={value}
                    defaultChecked={s.exchange_rate_source === value}
                    className="mt-0.5 size-5 shrink-0 accent-prune"
                  />
                  <span>
                    <span className="block font-semibold">{label}</span>
                    <span className="block text-sm text-muted">{detail}</span>
                  </span>
                </label>
              ))}
            </div>
          </Section>
        </div>

        <div className="flex flex-wrap items-center gap-3 border-t border-line pt-5">
          <SubmitButton>Enregistrer les paramètres</SubmitButton>
          <p className="text-sm text-muted">
            Chaque changement est noté dans le journal, avec l’ancienne valeur.
          </p>
        </div>
      </form>

      {me.permissions.includes("sellers.manage") && (
        <form
          action={setCommission}
          className="card mt-6 flex flex-wrap items-end gap-4 p-5 sm:p-6"
        >
          <div className="mr-auto min-w-0">
            <h2 className="font-semibold">Commission des vendeurs</h2>
            <p className="mt-1 text-sm text-muted">
              Le même pourcentage pour tous les vendeurs.
            </p>
          </div>
          <label className="text-sm font-semibold">
            Pourcentage
            <input
              name="percent"
              inputMode="decimal"
              autoComplete="off"
              required
              defaultValue={s.commission_percent}
              key={s.commission_percent}
              className="input mt-1.5 !w-32 tabular-nums"
            />
          </label>
          <SubmitButton>Enregistrer le taux</SubmitButton>
        </form>
      )}
    </>
  );
}
