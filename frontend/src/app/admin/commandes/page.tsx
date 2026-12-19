import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { orderAction, refundReturn, reviewReturn } from "@/features/admin/supplier-actions";
import { formatMoney } from "@/lib/format";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Commandes fournisseurs" };

interface Part {
  id: number;
  order_number: string;
  supplier: string;
  automatic: boolean;
  instructions: string[];
  status: string;
  external_order_id: string | null;
  payment_url: string | null;
  last_error: string | null;
  compliance: string[];
  lines: { sku: string; quantity: number }[];
  ship_to: Record<string, string>;
  tracking: string[];
}

interface Claim {
  id: number;
  order_number: string;
  item: string;
  bundle: string | null;
  refundable: string | null;
  currency: string | null;
  reason: string;
  description: string;
  status: string;
  within_deadline: boolean | null;
  resolution: string | null;
  refund: { status: "PENDING" | "SUCCEEDED" | "FAILED"; amount: string } | null;
  supplier_policy: string;
  package_state?: "UNOPENED" | "OPENED" | "SEAL_BROKEN" | null;
  guidance?: string[];
}

const PACKAGE = {
  UNOPENED: "Non ouvert",
  OPENED: "Ouvert",
  SEAL_BROKEN: "Opercule retiré",
};

const STATUS: Record<string, string> = {
  PENDING: "À envoyer",
  SUBMITTING: "Envoi en cours",
  SUBMITTED: "Envoyée",
  CONFIRMED: "Confirmée",
  SHIPPED: "Expédiée",
  DELIVERED: "Livrée",
  FAILED: "Refusée",
  UNKNOWN: "Résultat inconnu",
  CANCELLED: "Annulée",
};
const REASON: Record<string, string> = {
  DEFECT: "Défaut",
  DAMAGED: "Abîmé au transport",
  WRONG_ITEM: "Mauvais article",
  LOST: "Colis perdu",
  CHANGE_OF_MIND: "Changement d’avis",
  WRONG_SHADE: "Mauvaise teinte",
  ADVERSE_REACTION: "Réaction cutanée",
  EXPIRED: "Produit périmé",
  DEFECTIVE_PACKAGING: "Emballage défectueux",
  WRONG_SIZE: "Taille qui ne convient pas",
  WRONG_COLOR: "Couleur qui ne convient pas",
  NOT_AS_DESCRIBED: "Non conforme à la description",
};

function Hidden({ part, action }: { part: Part; action: string }) {
  return (
    <>
      <input type="hidden" name="part_id" value={part.id} />
      <input type="hidden" name="action" value={action} />
    </>
  );
}

export default async function OrdersPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("orders.manage");
  const { m } = await readParams(searchParams);
  const [orders, returns] = await Promise.all([
    api<{ items: Part[] }>("/admin/supplier-orders"),
    api<{ items: Claim[] }>("/admin/returns"),
  ]);
  if (!orders.ok || !returns.ok) return <Notice code={orders.code || returns.code} />;

  return (
    <>
      <PageHeader title="Commandes fournisseurs" />
      <Notice code={m} />
      {orders.data.items.length === 0 ? (
        <EmptyState
          title="Aucune commande fournisseur"
          detail="Elles sont créées après la confirmation du paiement d’une commande client."
        />
      ) : (
        <ul className="space-y-4">
          {orders.data.items.map((part) => {
            const open = ["PENDING", "FAILED"].includes(part.status);
            return (
              <li key={part.id} className="card p-5">
                <p className="flex flex-wrap items-center gap-2 font-semibold">
                  {part.order_number} · {part.supplier}
                  <span
                    className={`badge ${["FAILED", "UNKNOWN"].includes(part.status) ? "badge-danger" : ""}`}
                  >
                    {STATUS[part.status] ?? part.status}
                  </span>
                </p>
                <p className="mt-1 break-words text-sm">
                  {part.lines.map((l) => `${l.quantity} × ${l.sku}`).join(", ")}
                </p>
                <p className="break-words text-sm text-muted">
                  {Object.values(part.ship_to).join(", ")}
                </p>
                {part.instructions.length > 0 && (
                  <div className="mt-3 rounded-control bg-alerte-pale p-3 text-sm text-alerte">
                    <p className="font-semibold">Consignes à transmettre au fournisseur</p>
                    <ul className="mt-1 list-disc space-y-1 break-words pl-5">
                      {part.instructions.map((note) => (
                        <li key={note}>{note}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {part.external_order_id && (
                  <p className="text-sm text-muted">Référence : {part.external_order_id}</p>
                )}
                {part.tracking.length > 0 && (
                  <p className="break-all text-sm">Suivi : {part.tracking.join(", ")}</p>
                )}
                {part.compliance.map((note) => (
                  <p key={note} className="mt-1 break-words text-sm text-danger">
                    {note}
                  </p>
                ))}
                {part.last_error && (
                  <p className="mt-1 break-words text-sm text-danger">{part.last_error}</p>
                )}
                {part.payment_url && (
                  <p className="mt-2 text-sm">
                    <a href={part.payment_url} className="lien" target="_blank" rel="noreferrer">
                      Payer cette commande chez le fournisseur
                    </a>{" "}
                    (rien n’est expédié avant)
                  </p>
                )}
                <div className="mt-3 flex flex-wrap items-end gap-3">
                  {open && part.automatic && (
                    <form action={orderAction}>
                      <Hidden part={part} action="retry" />
                      <ConfirmButton
                        className="btn btn-secondary btn-sm"
                        title="Envoyer au fournisseur ?"
                        detail="Une commande réelle sera créée chez lui."
                      >
                        Envoyer
                      </ConfirmButton>
                    </form>
                  )}
                  {["UNKNOWN", "SUBMITTING"].includes(part.status) && (
                    <form action={orderAction}>
                      <Hidden part={part} action="reconcile" />
                      <SubmitButton className="btn btn-secondary btn-sm">
                        Vérifier chez le fournisseur
                      </SubmitButton>
                    </form>
                  )}
                  {(open || part.status === "UNKNOWN") && (
                    <form action={orderAction} className="flex flex-wrap items-end gap-2">
                      <Hidden part={part} action="submission" />
                      <label className="text-sm font-semibold">
                        Passée à la main, référence
                        <input name="external_order_id" required className="input mt-1" />
                      </label>
                      <SubmitButton className="btn btn-secondary btn-sm">Noter</SubmitButton>
                    </form>
                  )}
                  {["SUBMITTED", "CONFIRMED", "SHIPPED"].includes(part.status) && (
                    <form action={orderAction} className="flex flex-wrap items-end gap-2">
                      <Hidden part={part} action="tracking" />
                      <label className="text-sm font-semibold">
                        Transporteur
                        <input name="carrier" required className="input mt-1" />
                      </label>
                      <label className="text-sm font-semibold">
                        Numéro de suivi
                        <input name="tracking_number" required className="input mt-1" />
                      </label>
                      <label className="flex items-center gap-2 py-2 text-sm">
                        <input type="checkbox" name="delivered" /> Livré
                      </label>
                      <SubmitButton className="btn btn-secondary btn-sm">Ajouter</SubmitButton>
                    </form>
                  )}
                  {(open || part.status === "SUBMITTED") && (
                    <form action={orderAction}>
                      <Hidden part={part} action="cancel" />
                      <ConfirmButton
                        title="Marquer comme annulée ?"
                        detail="Ceci n’annule rien chez le fournisseur : faites-le d’abord dans son portail."
                      >
                        Annuler
                      </ConfirmButton>
                    </form>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <h2 className="titre-section mb-3 mt-10">Demandes de retour</h2>
      {returns.data.items.length === 0 && (
        <p className="card p-5 text-sm text-muted">Aucune demande.</p>
      )}
      <ul className="space-y-3">
        {returns.data.items.map((claim) => (
          <li key={claim.id} className="card p-5 text-sm">
            <p className="font-semibold">
              {claim.order_number} · {claim.item} · {REASON[claim.reason]}
              {claim.package_state && ` · ${PACKAGE[claim.package_state]}`}
            </p>
            {claim.refundable && claim.currency && (
              <p className="mt-1">
                Montant payé : {formatMoney(claim.refundable, claim.currency)}
                {claim.bundle && ` (part de l’ensemble « ${claim.bundle} », sans l’emballage)`}
              </p>
            )}
            {claim.guidance && claim.guidance.length > 0 && (
              <ul className="mt-2 list-disc space-y-0.5 pl-5 text-muted">
                {claim.guidance.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            )}
            <p className="mt-1 break-words">{claim.description}</p>
            <p className="mt-1 text-muted">
              {claim.within_deadline === null
                ? "Délai fournisseur inconnu."
                : claim.within_deadline
                  ? "Dans le délai du fournisseur."
                  : "Hors du délai du fournisseur."}{" "}
              {claim.supplier_policy}
            </p>
            {claim.status === "REQUESTED" ? (
              <form action={reviewReturn} className="mt-3 flex flex-wrap items-end gap-3">
                <input type="hidden" name="return_id" value={claim.id} />
                <label className="font-semibold">
                  Décision
                  <select name="resolution" className="input mt-1">
                    <option value="">Refuser</option>
                    <option value="REFUND">Accepter : remboursement</option>
                    <option value="REPLACEMENT">Accepter : remplacement</option>
                  </select>
                </label>
                <ConfirmButton
                  className="btn btn-secondary btn-sm"
                  title="Enregistrer la décision ?"
                  detail="Un remboursement accepté est envoyé tout de suite à Stripe : le client est remboursé du montant payé pour cet article."
                >
                  Enregistrer
                </ConfirmButton>
              </form>
            ) : claim.resolution === "REFUND" ? (
              <div className="mt-2 flex flex-wrap items-center gap-3">
                <p className="font-semibold">
                  {claim.refund?.status === "SUCCEEDED"
                    ? `Remboursé : ${formatMoney(claim.refund.amount, claim.currency ?? "CAD")}.`
                    : claim.refund?.status === "FAILED"
                      ? "Remboursement refusé par Stripe (par exemple une carte fermée)."
                      : claim.refund
                        ? "Remboursement en cours chez Stripe."
                        : "Acceptée : remboursement pas encore envoyé."}
                </p>
                {claim.refund?.status === "FAILED" && (
                  <form action={refundReturn}>
                    <input type="hidden" name="return_id" value={claim.id} />
                    <ConfirmButton
                      className="btn btn-secondary btn-sm"
                      title="Rembourser à nouveau ?"
                      detail="Une nouvelle demande de remboursement est envoyée à Stripe. Si la carte du client est fermée, Stripe peut la refuser encore : contactez alors le client."
                    >
                      Rembourser à nouveau
                    </ConfirmButton>
                  </form>
                )}
                {claim.refund?.status !== "SUCCEEDED" && claim.refund?.status !== "FAILED" && (
                  <form action={refundReturn}>
                    <input type="hidden" name="return_id" value={claim.id} />
                    <SubmitButton className="btn btn-secondary btn-sm">
                      {claim.refund ? "Vérifier" : "Envoyer le remboursement"}
                    </SubmitButton>
                  </form>
                )}
              </div>
            ) : (
              <p className="mt-2 font-semibold">
                {claim.status === "APPROVED"
                  ? "Acceptée : remplacement à commander à la main."
                  : "Refusée."}
              </p>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
