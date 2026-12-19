import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { CosmeticCompliance } from "@/components/admin/cosmetic-compliance";
import { PackagingProfile } from "@/components/admin/packaging-profile";
import { PriceFileForm } from "@/components/admin/price-file-form";
import { SupplierProfileSection } from "@/components/admin/supplier-profile";
import { SupplierBadges } from "@/components/admin/supplier-badges";
import { SynceeCatalogForm } from "@/components/admin/syncee-catalog-form";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { Field, Notice } from "@/components/ui/form";
import { Pagination } from "@/components/ui/pagination";
import { SubmitButton } from "@/components/ui/submit-button";
import {
  addDocument,
  addProduct,
  importProduct,
  reviewQuality,
  revokeCredentials,
  saveCredentials,
  setSupplierActive,
  syncCatalog,
  testConnection,
} from "@/features/admin/supplier-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { getBrands, getCategories } from "@/services/catalog";
import { requirePermission } from "@/services/session";
import type { PackagingOption } from "@/types/bundles";
import { PRODUCT_TYPES } from "@/types/catalog";
import { FASHION_TYPES } from "@/types/fashion";
import type {
  CosmeticItem,
  SupplierDetail,
  SupplierItem,
  SupplierShipping,
} from "@/types/suppliers";

export const metadata: Metadata = { title: "Fournisseur" };

// A price list can hold thousands of SKUs; the page shows one slice at a time.
const SHOWN = 40;
const QUALITY_PAGE = 10;
const QUALITY = {
  PENDING_VERIFICATION: "À vérifier",
  DOCUMENTATION_RECEIVED: "Documents reçus",
  VERIFIED: "Vérifié",
  REJECTED: "Rejeté",
};
const KINDS = {
  MATERIAL_DECLARATION: "Déclaration de matière",
  SILVER_925_CERTIFICATE: "Certificat argent 925",
  LAB_REPORT: "Rapport de laboratoire",
  NICKEL_RELEASE: "Test de libération du nickel",
  LEAD_CADMIUM: "Test plomb et cadmium",
  SUPPLIER_DOCUMENT: "Autre document fournisseur",
};

export default async function SupplierPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  const me = await requirePermission("suppliers.manage");
  const supplierId = Number((await params).id);
  if (!Number.isInteger(supplierId)) notFound();
  const query = await readParams(searchParams);
  const { m, q = "", shipping, country, qty } = query;
  const base = `/admin/suppliers/${supplierId}`;
  // Shipping data is read live from the supplier (rate-limited), so only when asked.
  const [detail, products, brands, categories, cosmetics, packaging, destinations, quote] =
    await Promise.all([
      api<SupplierDetail>(`${base}/status`),
      api<{ items: SupplierItem[] }>(`${base}/products`),
      getBrands(),
      getCategories(),
      api<{ items: CosmeticItem[] }>(`${base}/cosmetics`),
      api<{ items: PackagingOption[] }>(`${base}/packaging`),
      shipping ? api<SupplierShipping>(`${base}/shipping`) : null,
      country
        ? api<{ fee: string; currency: string; parcels: number }>(
            `${base}/shipping/quote?${new URLSearchParams({ country, quantity: qty || "1" })}`,
          )
        : null,
    ]);
  if (detail.status === 404) notFound();
  if (!detail.ok || !products.ok) return <Notice code={detail.code || products.code} />;

  const s = detail.data;
  const shipsRates = s.capabilities.includes("get_shipping_rates");
  const all = products.data.items;
  const needle = q.toLowerCase();
  const matches = all.filter((p) => `${p.sku} ${p.title}`.toLowerCase().includes(needle));
  const pages = Math.max(1, Math.ceil(matches.length / QUALITY_PAGE));
  const page = Math.min(Math.max(Number(query.page) || 1, 1), pages);
  const importable = [...new Map(all.filter((p) => !p.imported).map((p) => [p.external_id, p]))];
  const canVerify = me.permissions.includes("quality.verify");
  const hidden = <input type="hidden" name="supplier_id" value={s.id} />;
  const api_ = s.capabilities.includes("get_products");

  return (
    <>
      <PageHeader title={s.name}>
        <Link href="/admin/fournisseurs" className="lien inline-block py-1 text-sm">
          Tous les fournisseurs
        </Link>
      </PageHeader>
      <div className="mb-6">
        <SupplierBadges supplier={s} />
      </div>
      <Notice code={m} />

      <div className="mb-6 flex flex-wrap gap-3">
        <form action={setSupplierActive}>
          {hidden}
          <input type="hidden" name="is_active" value={String(!s.is_active)} />
          {s.is_active ? (
            <ConfirmButton
              title="Désactiver ce fournisseur ?"
              detail="Les produits qui ne dépendent que de lui seront retirés de la vente."
            >
              Désactiver
            </ConfirmButton>
          ) : (
            <SubmitButton className="btn btn-secondary btn-sm">Activer</SubmitButton>
          )}
        </form>
        {s.capabilities.length > 0 && (
          <form action={testConnection}>
            {hidden}
            <SubmitButton className="btn btn-secondary btn-sm">Tester la connexion</SubmitButton>
          </form>
        )}
        {api_ && (
          <form action={syncCatalog}>
            {hidden}
            <SubmitButton className="btn btn-primary btn-sm">
              Synchroniser catalogue, prix et stock
            </SubmitButton>
          </form>
        )}
      </div>

      <SupplierProfileSection supplier={s} />

      {s.integration === "WAITING_FOR_SUPPLIER_ACCESS" && (
        <p className="card mb-6 p-5 text-sm">
          Aucune requête n’est envoyée à ce fournisseur tant que sa documentation officielle et un
          accès n’ont pas été obtenus. Les articles et les commandes se saisissent à la main.
        </p>
      )}

      {shipsRates && (
        <section className="card mb-6 p-5 text-sm sm:p-6">
          <h2 className="titre-section">Destinations et frais de port</h2>
          <p className="mt-1 text-muted">
            Lus en direct chez le fournisseur (60 requêtes par heure). Un pays absent de sa liste
            bloque la création du produit pour ce pays.
          </p>
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <form>
              <input type="hidden" name="shipping" value="1" />
              <button className="btn btn-secondary btn-sm">Vérifier les destinations</button>
            </form>
            <form className="flex flex-wrap items-end gap-3">
              <label className="font-semibold">
                Pays
                <input
                  name="country"
                  defaultValue={country ?? "CA"}
                  maxLength={2}
                  pattern="[A-Z]{2}"
                  required
                  className="input mt-1.5 !w-20"
                />
              </label>
              <label className="font-semibold">
                Quantité
                <input
                  name="qty"
                  type="number"
                  min={1}
                  max={500}
                  defaultValue={qty ?? 1}
                  className="input mt-1.5 !w-24"
                />
              </label>
              <button className="btn btn-secondary btn-sm">Estimer le port</button>
            </form>
          </div>
          {destinations &&
            (destinations.ok ? (
              <p className="mt-3">
                Canada : {destinations.data.CA ? "livré" : "non listé"} · États-Unis :{" "}
                {destinations.data.US ? "livré" : "non listé"}
                <span className="block text-muted">
                  {destinations.data.destinations.length} pays publiés :{" "}
                  {destinations.data.destinations.join(", ") || "aucun"}
                </span>
              </p>
            ) : (
              <Notice code={destinations.code} />
            ))}
          {quote &&
            (quote.ok ? (
              <p className="mt-3">
                Port fournisseur vers {country} : {quote.data.fee} {quote.data.currency} HT,{" "}
                {quote.data.parcels} colis. Ce tarif n’engage pas un délai de livraison.
              </p>
            ) : (
              <Notice code={quote.code} />
            ))}
        </section>
      )}

      {s.cosmetics && cosmetics.ok && cosmetics.data.items.length > 0 && (
        <section aria-labelledby="conformite" className="mb-6">
          <h2 id="conformite" className="titre-section mb-1">
            Conformité cosmétique ({cosmetics.data.items.length})
          </h2>
          <p className="mb-3 text-sm text-muted">
            Un marché n’est autorisé que sur preuves enregistrées. Une déclaration du fournisseur ou
            une inscription FDA ne suffit pas seule. Sans autorisation pour un pays livré, le
            produit ne peut pas être publié.
          </p>
          <CosmeticCompliance
            items={cosmetics.data.items.slice(0, SHOWN)}
            supplierId={s.id}
            canReview={canVerify}
          />
        </section>
      )}

      {packaging.ok && <PackagingProfile supplierId={s.id} options={packaging.data.items} />}

      {s.credential_names.length > 0 && (
        <section className="card mb-6 p-5 sm:p-6">
          <h2 className="titre-section">Identifiants</h2>
          <p className="mt-1 text-sm text-muted">
            Chiffrés à l’enregistrement et jamais réaffichés. Un champ vide garde la valeur
            actuelle.
          </p>
          <form action={saveCredentials} className="mt-4 flex flex-wrap items-end gap-4">
            {hidden}
            {s.credential_names.map((name) => (
              <Field
                key={name}
                label={name}
                name={`secret_${name}`}
                type="password"
                autoComplete="off"
              />
            ))}
            <SubmitButton>Enregistrer</SubmitButton>
          </form>
          <form action={revokeCredentials} className="mt-4">
            {hidden}
            <ConfirmButton
              title="Supprimer les identifiants enregistrés ?"
              detail="Pensez aussi à renouveler la clé chez le fournisseur : la supprimer ici ne la désactive pas."
            >
              Supprimer les identifiants
            </ConfirmButton>
          </form>
        </section>
      )}

      {s.adapter_key === "syncee" && s.credentials === "CONFIGURED" && (
        <SynceeCatalogForm supplierId={s.id} />
      )}

      <PriceFileForm supplierId={s.id} synced={api_ && s.is_active} />

      {!api_ && (
        <details className="card mb-6 p-5 sm:p-6">
          <summary className="titre-section cursor-pointer">Ajouter un article à la main</summary>
          <form action={addProduct} className="mt-4 grid gap-4 sm:grid-cols-2">
            {hidden}
            <Field label="SKU du fournisseur" name="sku" required />
            <Field
              label="Référence du modèle"
              name="product_id"
              required
              hint="Commune aux tailles."
            />
            <Field label="Titre" name="title" required />
            <Field label="Taille ou option" name="option_label" />
            <Field label="Coût" name="cost" inputMode="decimal" required />
            <div>
              <label htmlFor="devise" className="label">
                Devise
              </label>
              <select id="devise" name="currency" className="input">
                <option>USD</option>
                <option>CAD</option>
                <option>EUR</option>
              </select>
            </div>
            <Field label="Matière annoncée" name="material_claim" />
            <Field label="Finition" name="finish" />
            <div className="sm:col-span-2">
              <SubmitButton>Ajouter l’article</SubmitButton>
            </div>
          </form>
        </details>
      )}

      {importable.length > 0 && (
        <details className="card mb-6 p-5 sm:p-6">
          <summary className="titre-section cursor-pointer">
            Créer un produit en brouillon (modèles disponibles : {importable.length})
          </summary>
          <form action={importProduct} className="mt-4 grid gap-4 sm:grid-cols-2">
            {hidden}
            <div className="sm:col-span-2">
              <label htmlFor="modele" className="label">
                Modèle du fournisseur
              </label>
              <select id="modele" name="external_id" className="input" required>
                {importable.slice(0, 500).map(([ref, p]) => (
                  <option key={ref} value={ref}>
                    {p.title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="marque" className="label">
                Marque
              </label>
              <select id="marque" name="brand_id" className="input" required>
                {brands.map((brand) => (
                  <option key={brand.id} value={brand.id}>
                    {brand.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="categorie" className="label">
                Catégorie
              </label>
              <select id="categorie" name="category_id" className="input" required>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.slug.replaceAll("-", " ")}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="type" className="label">
                Type de produit
              </label>
              <select
                id="type"
                name="product_type"
                defaultValue={
                  ["FRAGRANCE", "MAKEUP", ...FASHION_TYPES].find((t) => s.product_types.includes(t)) ??
                  (s.cosmetics ? "MAKEUP" : "JEWELRY")
                }
                className="input"
              >
                <option value="JEWELRY">Bijou</option>
                <option value="MAKEUP">Maquillage</option>
                <option value="FRAGRANCE">Parfum</option>
                {FASHION_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {PRODUCT_TYPES[type]}
                  </option>
                ))}
              </select>
            </div>
            <p className="text-sm text-muted sm:col-span-2">
              Le nom, la description, les photos et les modèles viennent du fournisseur. Laissez
              vides l’adresse web et le prix pour qu’ils soient calculés : vous corrigerez tout sur
              la fiche du brouillon.
            </p>
            <Field
              label="Adresse web (facultatif)"
              name="slug"
              pattern="[a-z0-9]+(-[a-z0-9]+)*"
              hint="Vide : tirée du nom du produit."
            />
            <Field
              label="Prix de vente CAD (facultatif)"
              name="price"
              inputMode="decimal"
              hint="Vide : le prix le plus bas qui garde 30 % de marge après coût, livraison et frais de paiement."
            />
            <Field
              label="Livraison fournisseur"
              name="shipping_cost"
              inputMode="decimal"
              required
              hint="Dans la devise du fournisseur."
            />
            <Field
              label="Quantité vendable si en stock"
              name="stock"
              type="number"
              min={1}
              max={1000}
              defaultValue={1}
              required
            />
            <div className="sm:col-span-2">
              <Field
                label="Adresse d’une image (facultatif)"
                name="image_url"
                type="url"
                hint="Vide : les photos du fournisseur."
              />
            </div>
            <fieldset className="flex gap-5 text-sm sm:col-span-2">
              <legend className="label">Pays livrés</legend>
              {["CA", "US"].map((country) => (
                <label key={country} className="flex items-center gap-2">
                  <input type="checkbox" name="countries" value={country} defaultChecked />
                  {country}
                </label>
              ))}
            </fieldset>
            <div className="sm:col-span-2">
              <SubmitButton>Créer le brouillon</SubmitButton>
            </div>
          </form>
        </details>
      )}

      <section aria-labelledby="qualite">
        <h2 id="qualite" className="titre-section mb-3">
          Qualité des articles ({all.length})
        </h2>
        {all.length > SHOWN && (
          <form className="mb-3 flex gap-2" role="search">
            <input
              name="q"
              defaultValue={q}
              aria-label="Chercher un SKU ou un titre"
              placeholder="SKU ou titre…"
              className="input !w-auto"
            />
            <button className="btn btn-secondary btn-sm">Chercher</button>
          </form>
        )}
        {matches.length === 0 && <p className="card p-5 text-sm text-muted">Aucun article.</p>}
        <ul className={matches.length ? "card divide-y divide-line" : ""}>
          {matches.slice((page - 1) * QUALITY_PAGE, page * QUALITY_PAGE).map((item) => (
            <li key={item.id} className="px-4 py-3 sm:px-5">
              <p className="flex flex-wrap items-center gap-2 font-semibold">
                {item.title} {item.option}
                <span
                  className={`badge ${item.status === "VERIFIED" ? "badge-succes" : item.status === "REJECTED" ? "badge-danger" : ""}`}
                >
                  {QUALITY[item.status]}
                </span>
              </p>
              <p className="mt-1 break-words text-sm text-muted">
                {item.sku} · {item.cost} {item.currency} · {item.in_stock ? "en stock" : "épuisé"}
                {s.jewelry && ` · matière annoncée : ${item.material_claim || "aucune"}`}
              </p>
              {item.documents.length > 0 && (
                <ul className="mt-2 text-sm">
                  {item.documents.map((d, i) => (
                    <li key={i} className="break-all">
                      {KINDS[d.kind as keyof typeof KINDS]} : {d.reference}
                    </li>
                  ))}
                </ul>
              )}
              {/* Cosmetics are reviewed in the compliance section, not as jewelry materials. */}
              {canVerify && s.jewelry && (
                <details className="mt-3">
                  <summary className="lien cursor-pointer text-sm">Examiner</summary>
                  <form action={addDocument} className="mt-3 flex flex-wrap items-end gap-3">
                    {hidden}
                    <input type="hidden" name="item_id" value={item.id} />
                    <label className="text-sm font-semibold">
                      Type de preuve
                      <select name="kind" className="input mt-1.5">
                        {Object.entries(KINDS).map(([value, label]) => (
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
                      Lot (facultatif)
                      <input name="batch_reference" className="input mt-1.5" />
                    </label>
                    <SubmitButton className="btn btn-secondary btn-sm">Ajouter</SubmitButton>
                  </form>
                  {item.missing_evidence.length > 0 && (
                    <p className="mt-2 text-sm text-muted">
                      Preuve encore requise :{" "}
                      {item.missing_evidence
                        .map((e) =>
                          e
                            .split(" or ")
                            .map((k) => KINDS[k as keyof typeof KINDS] ?? k)
                            .join(" ou "),
                        )
                        .join(", ")}
                      .
                    </p>
                  )}
                  <div className="mt-3 flex flex-wrap gap-3">
                    {(
                      [
                        ["VERIFIED", "Marquer vérifié", "btn btn-primary btn-sm"],
                        ["REJECTED", "Rejeter", "btn btn-danger btn-sm"],
                      ] as const
                    ).map(([status, label, style]) => (
                      <form key={status} action={reviewQuality}>
                        {hidden}
                        <input type="hidden" name="item_id" value={item.id} />
                        <input type="hidden" name="status" value={status} />
                        <SubmitButton
                          className={style}
                          disabled={status === "VERIFIED" && item.missing_evidence.length > 0}
                        >
                          {label}
                        </SubmitButton>
                      </form>
                    ))}
                  </div>
                </details>
              )}
            </li>
          ))}
        </ul>
        <Pagination
          path={`/admin/fournisseurs/${s.id}`}
          params={query}
          total={matches.length}
          pageSize={QUALITY_PAGE}
          anchor="qualite"
        />
      </section>

      {s.return_policy && (
        <section className="card mt-6 p-5 text-sm sm:p-6">
          <h2 className="titre-section">Retours acceptés par le fournisseur</h2>
          <p className="mt-2">{s.return_policy.refund_conditions}</p>
          <p className="mt-1">{s.return_policy.replacement_conditions}</p>
          <p className="mt-1">
            Délai de signalement d’un défaut : {s.return_policy.defect_claim_days ?? "inconnu"}{" "}
            jours.
          </p>
        </section>
      )}

      {s.logs.length > 0 && (
        <section className="mt-6" aria-labelledby="journal">
          <h2 id="journal" className="titre-section mb-3">
            Journal
          </h2>
          <ul className="card divide-y divide-line text-sm">
            {s.logs.map((log, i) => (
              <li key={i} className="flex flex-wrap gap-x-3 p-3">
                <span className={log.succeeded ? "text-succes" : "text-danger"}>
                  {log.succeeded ? "Réussi" : "Échec"}
                </span>
                <span>{log.operation.replaceAll("_", " ")}</span>
                <time className="text-muted" dateTime={log.at}>
                  {new Date(log.at).toLocaleString("fr-CA", { timeZone: "UTC" })} UTC
                </time>
                {log.message && <span className="w-full break-words">{log.message}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
