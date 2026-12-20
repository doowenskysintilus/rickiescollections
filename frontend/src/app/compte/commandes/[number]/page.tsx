import { notFound } from "next/navigation";

import { DeliveryNote } from "@/components/bundles/delivery-note";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { requestReturn } from "@/features/admin/supplier-actions";
import { getT, titled } from "@/lib/i18n/server";
import { ORDER_STATUS } from "@/lib/order-status";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";

export const generateMetadata = titled("Ma commande");

interface CustomerOrder {
  number: string;
  status: string;
  currency: string;
  total: string;
  shipping_total: string;
  packaging_total: string;
  tax_total: string;
  bundles: {
    id: number;
    title: string;
    quantity: number;
    unit_price: string;
    physical: boolean;
    parcels: number;
    packaging: string[];
    gift_message: string;
  }[];
  items: {
    id: number;
    bundle_id: number | null;
    title: string;
    quantity: number;
    unit_price: string;
    return_status: string | null;
    return: {
      resolution: string | null;
      exchange_for: string | null;
      carrier: string;
      tracking_number: string;
      label_url: string | null;
      received_at: string | null;
    } | null;
    exchange_options: { id: number; name: string }[];
  }[];
  shipments: {
    carrier: string;
    tracking_number: string;
    tracking_url: string | null;
    status: string;
    item_ids: number[];
    events: { status: string; at: string }[];
  }[];
}

const PARCEL: Record<string, string> = {
  LABEL_CREATED: "Étiquette créée",
  IN_TRANSIT: "En route",
  OUT_FOR_DELIVERY: "En livraison",
  DELIVERED: "Livré",
  EXCEPTION: "Incident de transport",
};
const RETURN: Record<string, string> = {
  REQUESTED: "Retour demandé",
  APPROVED: "Retour accepté",
  REJECTED: "Retour refusé",
};
const RESOLUTION: Record<string, string> = {
  REFUND: "remboursement",
  REPLACEMENT: "remplacement",
  EXCHANGE: "échange",
};

export default async function OrderPage({
  params,
  searchParams,
}: {
  params: Promise<{ number: string }>;
  searchParams: SearchParams;
}) {
  const t = await getT();
  await requireUser();
  const number = decodeURIComponent((await params).number);
  const { m } = await readParams(searchParams);
  const result = await api<CustomerOrder>(`/account/orders/${encodeURIComponent(number)}`);
  if (result.status === 404) notFound();
  if (!result.ok) return <Notice code={result.code} />;
  const order = result.data;
  const title = (id: number) => order.items.find((item) => item.id === id)?.title;

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={t("Commande {0}", order.number)}>
        <p className="text-muted">
          {t.text(ORDER_STATUS[order.status] ?? order.status)} ·{" "}
          {t.money(order.total, toCurrency(order.currency))}
          {Number(order.tax_total) > 0 &&
            t(" + taxes {0}", t.money(order.tax_total, toCurrency(order.currency)))}
        </p>
      </PageHeader>
      <Notice code={m} />

      {order.bundles.map((bundle) => (
        <section key={bundle.id} className="card mb-6 p-5 text-sm">
          <h2 className="titre-section">
            {bundle.quantity} × {bundle.title}
          </h2>
          <p className="mt-1 text-muted">{t("{0} chacun", t.money(bundle.unit_price, order.currency))}</p>
          <ul className="mt-2 list-disc pl-5">
            {order.items
              .filter((item) => item.bundle_id === bundle.id)
              .map((item) => (
                <li key={item.id}>
                  {item.quantity} × {item.title}
                </li>
              ))}
          </ul>
          {bundle.packaging.length > 0 && (
            <p className="mt-2">{t("Emballage : {0}", bundle.packaging.join(", "))}</p>
          )}
          {bundle.gift_message && (
            <p className="mt-1 break-words">{t("Carte : « {0} »", bundle.gift_message)}</p>
          )}
          <DeliveryNote physical={bundle.physical} maxParcels={bundle.parcels} className="mt-3" />
        </section>
      ))}

      <h2 className="titre-section mb-3">{t("Colis")}</h2>
      {order.shipments.length === 0 && (
        <p className="card p-5 text-sm text-muted">{t("Aucun colis expédié pour le moment.")}</p>
      )}
      <ul className="space-y-3">
        {order.shipments.map((s) => (
          <li key={s.tracking_number} className="card p-5 text-sm">
            <p className="font-semibold">
              {t.text(PARCEL[s.status] ?? s.status)} · {s.carrier}
            </p>
            <p className="mt-1 break-all">
              {s.tracking_url ? (
                <a href={s.tracking_url} className="lien" target="_blank" rel="noreferrer">
                  {t("Suivre le colis {0}", s.tracking_number)}
                </a>
              ) : (
                s.tracking_number
              )}
            </p>
            <p className="mt-1 text-muted">{s.item_ids.map(title).join(", ")}</p>
            {s.events.length > 1 && (
              <ol
                className="mt-3 space-y-1 border-l-2 border-line pl-4"
                aria-label={t("Historique du colis")}
              >
                {s.events.map((e) => (
                  <li key={`${e.status}-${e.at}`}>
                    <span className="text-muted">{t.day(e.at)}</span> ·{" "}
                    {t.text(PARCEL[e.status] ?? e.status)}
                  </li>
                ))}
              </ol>
            )}
          </li>
        ))}
      </ul>

      <h2 className="titre-section mb-3 mt-8">{t("Articles")}</h2>
      <ul className="space-y-3">
        {order.items.map((item) => (
          <li key={item.id} className="card p-5 text-sm">
            <p className="font-semibold">
              {item.quantity} × {item.title}
            </p>
            <p className="text-muted">
              {t("{0} l’unité{1}", t.money(item.unit_price, order.currency), item.bundle_id ? t(" (part du prix de l’ensemble)") : "")}
            </p>
            {item.return_status ? (
              <div className="mt-2 space-y-1">
                <p className="badge">
                  {t.text(RETURN[item.return_status])}
                  {item.return?.resolution && `${t(" : ")}${t.text(RESOLUTION[item.return.resolution])}`}
                </p>
                {item.return?.exchange_for && (
                  <p>{t("Taille ou couleur demandée en échange : {0}", item.return.exchange_for)}</p>
                )}
                {item.return?.label_url && (
                  <p>
                    <a href={item.return.label_url} className="lien" target="_blank" rel="noreferrer">
                      {t("Étiquette de retour")}
                    </a>
                  </p>
                )}
                {item.return?.tracking_number && (
                  <p className="break-all text-muted">
                    {t("Colis retour : {0} {1}", item.return.carrier, item.return.tracking_number)}
                  </p>
                )}
                {item.return?.received_at && (
                  <p className="text-muted">{t("Reçu le {0}", t.day(item.return.received_at))}</p>
                )}
              </div>
            ) : (
              <details className="mt-2">
                <summary className="lien cursor-pointer">{t("Signaler un problème")}</summary>
                <form action={requestReturn} className="mt-3 space-y-3">
                  <input type="hidden" name="number" value={order.number} />
                  <input type="hidden" name="order_item_id" value={item.id} />
                  <label className="block font-semibold">
                    {t("Motif")}
                    <select name="reason" className="input mt-1">
                      <option value="DEFECT">{t("Article défectueux")}</option>
                      <option value="DAMAGED">{t("Abîmé au transport")}</option>
                      <option value="WRONG_ITEM">{t("Mauvais article")}</option>
                      <option value="LOST">{t("Colis jamais reçu")}</option>
                      <option value="CHANGE_OF_MIND">{t("J’ai changé d’avis")}</option>
                      <option value="WRONG_SIZE">{t("La taille ne me va pas")}</option>
                      <option value="WRONG_COLOR">{t("La couleur ne me convient pas")}</option>
                      <option value="NOT_AS_DESCRIBED">{t("Ne correspond pas à la description")}</option>
                      <option value="WRONG_SHADE">{t("Mauvaise teinte (maquillage)")}</option>
                      <option value="ADVERSE_REACTION">
                        {t("Réaction cutanée (maquillage, parfum)")}
                      </option>
                      <option value="EXPIRED">{t("Produit périmé")}</option>
                      <option value="DEFECTIVE_PACKAGING">{t("Emballage défectueux")}</option>
                    </select>
                  </label>
                  {item.exchange_options.length > 0 && (
                    <label className="block font-semibold">
                      {t("Échanger contre (taille ou couleur)")}
                      <select name="exchange_variant_id" className="input mt-1">
                        <option value="">{t("Pas d’échange")}</option>
                        {item.exchange_options.map((option) => (
                          <option key={option.id} value={option.id}>
                            {t.variant(option.name)}
                          </option>
                        ))}
                      </select>
                      <span className="mt-1 block text-xs font-normal text-muted">
                        {t("L’échange dépend du stock du fournisseur ; à défaut, nous vous proposerons un remboursement.")}
                      </span>
                    </label>
                  )}
                  <label className="block font-semibold">
                    {t("État de l’emballage (maquillage, parfum)")}
                    <select name="package_state" className="input mt-1">
                      <option value="">{t("Non concerné")}</option>
                      <option value="UNOPENED">{t("Jamais ouvert")}</option>
                      <option value="SEAL_BROKEN">{t("Opercule retiré")}</option>
                      <option value="OPENED">{t("Ouvert ou utilisé")}</option>
                    </select>
                  </label>
                  <label className="block font-semibold">
                    {t("Précisions")}
                    <textarea name="description" maxLength={1000} rows={3} className="input mt-1" />
                  </label>
                  <SubmitButton className="btn btn-secondary btn-sm">{t("Envoyer")}</SubmitButton>
                </form>
              </details>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
