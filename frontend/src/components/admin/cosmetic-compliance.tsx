import { SubmitButton } from "@/components/ui/submit-button";
import {
  addCosmeticDocument,
  reviewMarket,
  saveCosmeticProfile,
} from "@/features/admin/supplier-actions";
import type { CosmeticItem, MarketCode } from "@/types/suppliers";

export const COSMETIC_DOCUMENTS: Record<string, string> = {
  SAFETY_ASSESSMENT: "Évaluation de la sécurité",
  PRODUCT_INFORMATION_FILE: "Dossier d’information produit (UE)",
  CPNP_NOTIFICATION: "Notification CPNP (UE)",
  HEALTH_CANADA_NOTIFICATION: "Déclaration de cosmétique à Santé Canada",
  FDA_PRODUCT_LISTING: "Inscription du produit à la FDA (MoCRA)",
  LABEL_ARTWORK: "Étiquette",
  CERTIFICATE_OF_ANALYSIS: "Certificat d’analyse",
  SUPPLIER_DECLARATION: "Déclaration du fournisseur (insuffisante seule)",
};
const MARKETS: Record<MarketCode, string> = {
  CA: "Canada",
  US: "États-Unis",
  EU: "Union européenne",
};
const ELIGIBILITY: Record<string, [string, string]> = {
  CANADA_APPROVED_FOR_SALE: ["Vente autorisée au Canada", "badge-succes"],
  US_APPROVED_FOR_SALE: ["Vente autorisée aux États-Unis", "badge-succes"],
  EU_APPROVED_FOR_SALE: ["Vente autorisée dans l’UE", "badge-succes"],
  PENDING_REVIEW: ["En attente d’examen", ""],
  REJECTED: ["Refusé", "badge-danger"],
};
const STATUS = { PENDING_REVIEW: "À examiner", APPROVED: "Autorisé", REJECTED: "Refusé" };

// The API states its rules in English; the team reads them in French.
const GAPS: [RegExp, (m: RegExpMatchArray) => string][] = [
  [/^No cosmetic compliance record\.$/, () => "Aucune fiche de conformité."],
  [/^The full ingredient list \(INCI\) is missing\.$/, () => "Liste INCI complète manquante."],
  [/^Manufacturer and country/, () => "Fabricant et pays de fabrication requis (traçabilité)."],
  [/^An expiry date or a period/, () => "Date de péremption ou durée après ouverture requise."],
  [/^The product is expired\.$/, () => "Produit périmé : il ne peut pas être vendu."],
  [/^Labeling information is missing\.$/, () => "Informations d’étiquetage manquantes."],
  [/^Unsupported medical claim: (.+)\.$/, (m) => `Allégation médicale interdite : « ${m[1]} ».`],
  [
    /^The responsible person or importer for (\w+) is required\.$/,
    (m) => `Personne responsable ou importateur requis (${MARKETS[m[1] as MarketCode] ?? m[1]}).`,
  ],
  [
    /^Missing document: (\w+)\.$/,
    (m) => `Document manquant : ${COSMETIC_DOCUMENTS[m[1]] ?? m[1]}.`,
  ],
];

function french(gap: string): string {
  for (const [pattern, say] of GAPS) {
    const match = gap.match(pattern);
    if (match) return say(match);
  }
  return gap;
}

function Text({
  label,
  name,
  value,
  hint,
  area,
  ...rest
}: {
  label: string;
  name: string;
  value?: string | number | null;
  hint?: string;
  area?: boolean;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "value">) {
  return (
    <label className="block text-sm font-semibold">
      {label}
      {area ? (
        <textarea name={name} defaultValue={value ?? ""} rows={3} className="input mt-1.5" />
      ) : (
        <input name={name} defaultValue={value ?? ""} className="input mt-1.5" {...rest} />
      )}
      {hint && <span className="mt-1 block font-normal text-muted">{hint}</span>}
    </label>
  );
}

export function CosmeticCompliance({
  items,
  supplierId,
  canReview,
}: {
  items: CosmeticItem[];
  supplierId: number;
  canReview: boolean;
}) {
  return (
    <ul className="space-y-3">
      {items.map((item) => {
        const hidden = (
          <>
            <input type="hidden" name="supplier_id" value={supplierId} />
            <input type="hidden" name="item_id" value={item.id} />
          </>
        );
        const p = item.profile;
        return (
          <li key={item.id} className="card p-4 sm:p-5">
            <p className="flex flex-wrap items-center gap-2 font-semibold">
              {item.title}
              {item.eligibility.map((label) => (
                <span key={label} className={`badge ${ELIGIBILITY[label]?.[1] ?? ""}`}>
                  {ELIGIBILITY[label]?.[0] ?? label}
                </span>
              ))}
            </p>
            <p className="mt-1 break-all text-sm text-muted">EAN ou SKU : {item.sku}</p>
            {item.gaps.length > 0 && (
              <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm text-danger">
                {item.gaps.map((gap) => (
                  <li key={gap}>{french(gap)}</li>
                ))}
              </ul>
            )}

            {canReview && (
              <>
                <details className="mt-3">
                  <summary className="lien cursor-pointer text-sm">Fiche de conformité</summary>
                  <p className="mt-2 text-sm text-muted">
                    Recopiez seulement ce que disent l’étiquette et les documents. Un champ inconnu
                    reste vide. Modifier la fiche remet les autorisations à examiner.
                  </p>
                  <form action={saveCosmeticProfile} className="mt-3 grid gap-4 sm:grid-cols-2">
                    {hidden}
                    <div className="sm:col-span-2">
                      <Text label="Liste INCI complète" name="inci" value={p?.inci} area />
                    </div>
                    <Text label="Fabricant" name="manufacturer" value={p?.manufacturer} />
                    <Text
                      label="Pays de fabrication"
                      name="country_of_manufacture"
                      value={p?.country_of_manufacture}
                      maxLength={2}
                      pattern="[A-Za-z]{2}"
                      hint="Code à deux lettres, par exemple IT."
                    />
                    <Text label="Numéro de lot" name="batch_number" value={p?.batch_number} />
                    <Text
                      label="Date de péremption"
                      name="expires_on"
                      type="date"
                      value={p?.expires_on}
                    />
                    <Text
                      label="Durée après ouverture (mois)"
                      name="period_after_opening_months"
                      type="number"
                      min={1}
                      max={120}
                      value={p?.period_after_opening_months}
                    />
                    <Text
                      label="Personne responsable ou importateur"
                      name="responsible_person"
                      value={p?.responsible_person}
                    />
                    <div className="sm:col-span-2">
                      <Text label="Étiquetage" name="labeling" value={p?.labeling} area />
                    </div>
                    <div className="sm:col-span-2">
                      <Text
                        label="Allégations du fabricant"
                        name="claims"
                        value={p?.claims}
                        area
                        hint="Une allégation médicale (guérit, traite…) bloque la vente."
                      />
                    </div>
                    <label className="flex min-h-11 items-center gap-3 text-sm font-semibold">
                      <input
                        type="checkbox"
                        name="restricted_shipping"
                        defaultChecked={p?.restricted_shipping}
                        className="size-5"
                      />
                      Transport restreint ou manutention particulière
                    </label>
                    <Text label="Consignes de manutention" name="handling_notes" value={p?.handling_notes} />
                    <div className="sm:col-span-2">
                      <SubmitButton className="btn btn-secondary btn-sm">
                        Enregistrer la fiche
                      </SubmitButton>
                    </div>
                  </form>
                </details>

                <details className="mt-2">
                  <summary className="lien cursor-pointer text-sm">
                    Documents ({item.documents.length})
                  </summary>
                  {item.documents.length > 0 && (
                    <ul className="mt-2 text-sm">
                      {item.documents.map((d, i) => (
                        <li key={i} className="break-all">
                          {COSMETIC_DOCUMENTS[d.kind] ?? d.kind} : {d.reference}
                          {d.issued_on && ` (${d.issued_on})`}
                        </li>
                      ))}
                    </ul>
                  )}
                  <form action={addCosmeticDocument} className="mt-3 flex flex-wrap items-end gap-3">
                    {hidden}
                    <label className="text-sm font-semibold">
                      Type
                      <select name="kind" className="input mt-1.5">
                        {Object.entries(COSMETIC_DOCUMENTS).map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="text-sm font-semibold">
                      Référence du document
                      <input name="reference" required className="input mt-1.5" />
                    </label>
                    <label className="text-sm font-semibold">
                      Date
                      <input name="issued_on" type="date" className="input mt-1.5" />
                    </label>
                    <SubmitButton className="btn btn-secondary btn-sm">Ajouter</SubmitButton>
                  </form>
                </details>

                <div className="mt-3 divide-y divide-line rounded-control border border-line">
                  {(Object.keys(MARKETS) as MarketCode[]).map((market) => {
                    const m = item.markets[market];
                    return (
                      <div key={market} className="flex flex-wrap items-center gap-3 p-3 text-sm">
                        <span className="w-36 font-semibold">{MARKETS[market]}</span>
                        <span
                          className={`badge ${m.status === "APPROVED" ? "badge-succes" : m.status === "REJECTED" ? "badge-danger" : ""}`}
                        >
                          {STATUS[m.status]}
                        </span>
                        {m.missing.length > 0 && m.status !== "APPROVED" && (
                          <span className="w-full text-muted sm:w-auto sm:flex-1">
                            {m.missing.length} élément{m.missing.length > 1 ? "s" : ""} manquant
                            {m.missing.length > 1 ? "s" : ""} :{" "}
                            {m.missing.map(french).join(" ")}
                          </span>
                        )}
                        <div className="ml-auto flex gap-2">
                          {(
                            [
                              ["APPROVED", "Autoriser", "btn btn-primary btn-sm"],
                              ["REJECTED", "Refuser", "btn btn-danger btn-sm"],
                            ] as const
                          ).map(([status, label, style]) => (
                            <form key={status} action={reviewMarket}>
                              {hidden}
                              <input type="hidden" name="market" value={market} />
                              <input type="hidden" name="status" value={status} />
                              <SubmitButton
                                className={style}
                                disabled={
                                  m.status === status ||
                                  (status === "APPROVED" && m.missing.length > 0)
                                }
                              >
                                {label}
                              </SubmitButton>
                            </form>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </li>
        );
      })}
    </ul>
  );
}
