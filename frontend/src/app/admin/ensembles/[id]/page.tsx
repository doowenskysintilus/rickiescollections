import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { BundleForm } from "@/components/admin/bundle-form";
import { DeliveryNote } from "@/components/bundles/delivery-note";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { setBundleActive } from "@/features/admin/bundle-actions";
import { formatMoney } from "@/lib/format";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { BUNDLE_STATUS, type AdminBundle, type BundleChoices } from "@/types/bundles";

export const metadata: Metadata = { title: "Ensemble" };

const MARGIN_ERRORS = {
  component_unavailable: "un article n’est pas livrable.",
  exchange_rate_missing: "il manque un taux de change.",
  price_missing: "le prix est nul.",
};
const FIGURES = [
  ["net_revenue", "Revenu hors taxes"],
  ["component_cost", "Coût des articles"],
  ["supplier_shipping", "Port des fournisseurs"],
  ["packaging_cost", "Emballage et assemblage"],
  ["payment_fee", "Frais de paiement"],
  ["commission", "Commission vendeur"],
  ["net_contribution", "Reste après tous les frais"],
] as const;

export default async function EditBundlePage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  const me = await requirePermission("catalog.write");
  const id = Number((await params).id);
  if (!Number.isInteger(id)) notFound();
  const { m, taxes } = await readParams(searchParams);
  const percent = Math.min(Math.max(Number((taxes ?? "").replace(",", ".")) || 0, 0), 99);
  const [result, choices] = await Promise.all([
    api<AdminBundle>(`/admin/bundles/${id}?tax_rate=${percent / 100}`),
    api<BundleChoices>("/admin/bundle-choices"),
  ]);
  if (result.status === 404) notFound();
  if (!result.ok || !choices.ok) return <Notice code={result.code || choices.code} />;
  // The form sends the draft back as is: the API refuses any other field.
  const { id: _, status, gaps, margins, preview, ...draft } = result.data;
  const active = status === "ACTIVE";

  return (
    <>
      <PageHeader title={draft.title}>
        <Link href="/admin/ensembles" className="lien inline-block py-1 text-sm">
          Tous les ensembles
        </Link>
      </PageHeader>
      <Notice code={m} />

      <section className="card mb-6 p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p>
            État :{" "}
            <span className={`badge ${active && !gaps.length ? "badge-succes" : "badge-neutre"}`}>
              {BUNDLE_STATUS[status]}
            </span>
          </p>
          <div className="flex flex-wrap gap-3">
            {active && !gaps.length && (
              <Link href={`/ensembles/${draft.slug}`} className="btn btn-ghost btn-sm">
                Voir dans la boutique
              </Link>
            )}
            {me.permissions.includes("catalog.publish") && (
              <form action={setBundleActive}>
                <input type="hidden" name="id" value={id} />
                <input type="hidden" name="active" value={String(!active)} />
                <SubmitButton
                  className={`btn btn-sm ${active ? "btn-danger" : "btn-primary"}`}
                  disabled={!active && gaps.length > 0}
                >
                  {active ? "Désactiver" : "Mettre en vente"}
                </SubmitButton>
              </form>
            )}
          </div>
        </div>
        {gaps.length > 0 && (
          <>
            <h2 className="mt-4 font-semibold text-danger">À régler avant la vente</h2>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
              {gaps.map((gap) => (
                <li key={gap}>{gap}</li>
              ))}
            </ul>
          </>
        )}
      </section>

      <div className="mb-6 grid items-start gap-6 lg:grid-cols-2">
        <section className="card p-5 sm:p-6">
          <h2 className="titre-section">Aperçu du contenu</h2>
          <p className="mt-2 text-xl font-bold tabular-nums">
            {preview.price ? formatMoney(preview.price, preview.currency) : "Prix inconnu"}
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {preview.items.map((item, i) => (
              <li key={i}>
                {item.quantity} ×{" "}
                {item.choices.map((c) => `${c.title} (${c.name})`).join(" ou ") ||
                  "article indisponible"}
              </li>
            ))}
            {preview.packaging.map((p) => (
              <li key={p.id}>
                {p.label} ({p.included ? "inclus" : "en option"},{" "}
                {formatMoney(p.price, preview.currency)})
              </li>
            ))}
          </ul>
          <DeliveryNote
            physical={preview.physical}
            maxParcels={preview.max_parcels}
            className="mt-4"
          />
        </section>

        <section className="card p-5 sm:p-6">
          <h2 className="titre-section">Marge</h2>
          <p className="mt-1 text-sm text-muted">
            Cas le moins favorable : choix le plus coûteux et port payé pour chaque article. La
            livraison payée par le client et les frais de mise en place ne sont pas comptés. Les taxes sont reversées :
            elles n’augmentent que les frais de paiement.
          </p>
          <form className="mt-3 flex items-end gap-3">
            <label className="text-sm font-semibold">
              Taxes (%)
              <input
                name="taxes"
                inputMode="decimal"
                defaultValue={percent || ""}
                className="input mt-1.5 block !w-24 font-normal"
              />
            </label>
            <button className="btn btn-secondary btn-sm">Recalculer</button>
          </form>
          {margins.map((margin) => (
            <div key={margin.country} className="mt-4 border-t border-line pt-4 text-sm">
              <h3 className="font-semibold">
                {margin.country === "CA" ? "Canada" : "États-Unis"}
                {!margin.error && !margin.profitable && (
                  <span className="badge badge-danger ml-2">Marge insuffisante</span>
                )}
              </h3>
              {margin.error ? (
                <p className="mt-1 text-danger">
                  Marge impossible à calculer : {MARGIN_ERRORS[margin.error]}
                </p>
              ) : (
                <dl className="mt-2 space-y-1">
                  {FIGURES.map(
                    ([key, label]) =>
                      margin[key] !== undefined && (
                        <div
                          key={key}
                          className={`flex justify-between gap-3 ${key === "net_contribution" ? "font-bold" : ""}`}
                        >
                          <dt>{label}</dt>
                          <dd className="tabular-nums">
                            {formatMoney(String(margin[key]), margin.currency)}
                          </dd>
                        </div>
                      ),
                  )}
                </dl>
              )}
            </div>
          ))}
        </section>
      </div>

      <BundleForm
        key={JSON.stringify(draft)}
        id={id}
        initial={draft}
        choices={choices.data}
        suppliers={choices.data.suppliers}
      />
    </>
  );
}
