"use client";

import { useActionState, useState } from "react";

import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveBundle } from "@/features/admin/bundle-actions";
import { formatMoney } from "@/lib/format";
import {
  BUNDLE_TYPES,
  CAPABILITIES,
  PACKAGING_STATUS,
  type BundleChoices,
  type BundleDraft,
  type BundleType,
} from "@/types/bundles";

const EMPTY: BundleDraft = {
  title: "",
  slug: "",
  description: "",
  image_url: null,
  bundle_type: "MULTI_SUPPLIER_VIRTUAL_BUNDLE",
  assembly_supplier_id: null,
  currency: "CAD",
  pricing: "PERCENT_OFF",
  fixed_price: null,
  discount_percent: "10",
  destination_countries: ["CA"],
  items: [{ label: "", quantity: 1, variant_ids: [] }],
  packaging: [],
};
const KITTING = ["KIT_ASSEMBLY", "MULTI_PRODUCT_KITTING"];
const slugify = (title: string) =>
  title
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
const number = (value: string | null) => (value ?? "").replace(",", ".");

export function BundleForm({
  id,
  initial,
  choices,
  suppliers,
}: {
  id?: number;
  initial?: BundleDraft;
  choices: BundleChoices;
  suppliers: { id: number; name: string }[];
}) {
  const [draft, setDraft] = useState(initial ?? EMPTY);
  const [code, action] = useActionState(saveBundle, "");
  const set = (changes: Partial<BundleDraft>) => setDraft((old) => ({ ...old, ...changes }));
  const setItem = (index: number, changes: Partial<BundleDraft["items"][number]>) =>
    set({ items: draft.items.map((item, i) => (i === index ? { ...item, ...changes } : item)) });
  const setPackaging = (optionId: number, changes: Partial<BundleDraft["packaging"][number]>) =>
    set({
      packaging: draft.packaging.map((p) => (p.option_id === optionId ? { ...p, ...changes } : p)),
    });

  const variants = new Map(choices.variants.map((v) => [v.id, v]));
  const options = choices.packaging.filter(
    (o) => !KITTING.includes(o.capability) && o.status !== "NOT_OFFERED",
  );
  const fixed = draft.pricing === "FIXED";
  const payload: BundleDraft = {
    ...draft,
    image_url: draft.image_url || null,
    fixed_price: fixed ? number(draft.fixed_price) : null,
    discount_percent: fixed ? "0" : number(draft.discount_percent) || "0",
    packaging: draft.packaging.map((p) => ({ ...p, price: number(p.price) || "0" })),
  };
  const complete = draft.items.length > 0 && draft.items.every((item) => item.variant_ids.length);

  return (
    <form action={action} className="space-y-6">
      {code &&
        (code === "validation_error" ? (
          <p role="alert" className="rounded-control bg-danger-pale px-4 py-3 text-sm text-danger">
            Vérifiez le titre, l’adresse web, l’adresse de l’image, les prix et les pays.
          </p>
        ) : (
          <Notice code={code} />
        ))}
      {id && <input type="hidden" name="id" value={id} />}
      <input type="hidden" name="payload" value={JSON.stringify(payload)} />

      <section className="card grid gap-4 p-5 sm:grid-cols-2 sm:p-6">
        <Field
          label="Titre"
          name="title"
          value={draft.title}
          maxLength={200}
          required
          onChange={(e) =>
            set({
              title: e.target.value,
              // The address follows the title until someone changes it.
              slug: draft.slug === slugify(draft.title) ? slugify(e.target.value) : draft.slug,
            })
          }
        />
        <Field
          label="Adresse web"
          name="slug"
          value={draft.slug}
          pattern="[a-z0-9]+(-[a-z0-9]+)*"
          required
          hint="Minuscules, chiffres et tirets."
          onChange={(e) => set({ slug: e.target.value })}
        />
        <div className="sm:col-span-2">
          <label htmlFor="description" className="label">
            Description
          </label>
          <textarea
            id="description"
            rows={3}
            maxLength={5000}
            value={draft.description}
            onChange={(e) => set({ description: e.target.value })}
            className="input"
          />
        </div>
        <Field
          label="Nom en anglais"
          name="title_en"
          lang="en"
          required
          maxLength={200}
          value={draft.title_en ?? ""}
          hint="Le nom et la description doivent exister dans les deux langues pour la mise en vente."
          onChange={(e) => set({ title_en: e.target.value })}
        />
        <div className="sm:col-span-2">
          <label htmlFor="description-en" className="label">
            Description en anglais
          </label>
          <textarea
            id="description-en"
            lang="en"
            rows={3}
            maxLength={5000}
            required={draft.description.trim() !== ""}
            value={draft.description_en ?? ""}
            onChange={(e) => set({ description_en: e.target.value })}
            className="input"
          />
        </div>
        <div className="sm:col-span-2">
          <Field
            label="Adresse de l’image (facultatif)"
            name="image_url"
            type="url"
            value={draft.image_url ?? ""}
            hint="Sans image, la page montre les photos des articles. Ne montrez un coffret que s’il est vraiment assemblé."
            onChange={(e) => set({ image_url: e.target.value })}
          />
        </div>
        <div>
          <label htmlFor="type-ensemble" className="label">
            Type
          </label>
          <select
            id="type-ensemble"
            value={draft.bundle_type}
            onChange={(e) => set({ bundle_type: e.target.value as BundleType })}
            className="input"
          >
            {Object.entries(BUNDLE_TYPES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="assembleur" className="label">
            Assemblage
          </label>
          <select
            id="assembleur"
            value={draft.assembly_supplier_id ?? ""}
            aria-describedby="assembleur-aide"
            onChange={(e) => set({ assembly_supplier_id: Number(e.target.value) || null })}
            className="input"
          >
            <option value="">Aucun : chaque fournisseur envoie son colis</option>
            {suppliers.map((s) => (
              <option key={s.id} value={s.id}>
                Un seul colis assemblé par {s.name}
              </option>
            ))}
          </select>
          <p id="assembleur-aide" className="mt-1.5 text-sm text-muted">
            Un assembleur doit l’avoir confirmé par écrit et vendre tous les articles.
          </p>
        </div>
        <fieldset>
          <legend className="label">Pays livrés</legend>
          <div className="flex gap-5 text-sm">
            {["CA", "US"].map((country) => (
              <label key={country} className="flex min-h-11 items-center gap-2">
                <input
                  type="checkbox"
                  checked={draft.destination_countries.includes(country)}
                  onChange={(e) =>
                    set({
                      destination_countries: e.target.checked
                        ? [...draft.destination_countries, country]
                        : draft.destination_countries.filter((c) => c !== country),
                    })
                  }
                />
                {country === "CA" ? "Canada" : "États-Unis"}
              </label>
            ))}
          </div>
        </fieldset>
      </section>

      <section className="card p-5 sm:p-6">
        <h2 className="titre-section">Articles</h2>
        <p className="mt-1 text-sm text-muted">
          Un article par emplacement. Un ensemble personnalisable peut en proposer plusieurs : le
          client en choisit un.
        </p>
        <ol className="mt-4 space-y-4">
          {draft.items.map((item, i) => (
            <li key={i} className="rounded-control border border-line p-4">
              <div className="flex flex-wrap items-end gap-3">
                <label className="min-w-0 flex-1 basis-48 text-sm font-semibold">
                  Nom de l’emplacement (facultatif)
                  <input
                    value={item.label}
                    maxLength={100}
                    onChange={(e) => setItem(i, { label: e.target.value })}
                    className="input mt-1.5 font-normal"
                  />
                </label>
                <label className="text-sm font-semibold">
                  Quantité
                  <input
                    type="number"
                    min={1}
                    max={20}
                    required
                    value={item.quantity || ""}
                    onChange={(e) => setItem(i, { quantity: Number(e.target.value) })}
                    className="input mt-1.5 block !w-24 font-normal"
                  />
                </label>
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  disabled={draft.items.length === 1}
                  onClick={() => set({ items: draft.items.filter((_, k) => k !== i) })}
                >
                  Retirer<span className="sr-only"> l’emplacement {i + 1}</span>
                </button>
              </div>
              <ul className="mt-3 space-y-2">
                {item.variant_ids.map((variantId) => {
                  const v = variants.get(variantId);
                  return (
                    <li key={variantId} className="flex items-center justify-between gap-3 text-sm">
                      <span className="min-w-0">
                        <span className="font-semibold">{v?.title ?? `Article n° ${variantId}`}</span>
                        <span className="block text-muted">
                          {v
                            ? `${formatMoney(v.price, v.currency)}, ${v.suppliers.join(", ") || "sans fournisseur"}`
                            : "N’est plus en vente"}
                        </span>
                      </span>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() =>
                          setItem(i, { variant_ids: item.variant_ids.filter((x) => x !== variantId) })
                        }
                      >
                        Enlever<span className="sr-only"> {v?.title}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
              {(draft.bundle_type === "CUSTOMIZABLE_BUNDLE" || item.variant_ids.length === 0) && (
                <select
                  aria-label={`Ajouter un article à l’emplacement ${i + 1}`}
                  value=""
                  onChange={(e) =>
                    setItem(i, { variant_ids: [...item.variant_ids, Number(e.target.value)] })
                  }
                  className="input mt-3"
                >
                  <option value="">Choisir un article…</option>
                  {choices.variants
                    .filter((v) => !item.variant_ids.includes(v.id))
                    .map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.title}, {v.suppliers.join(", ") || "sans fournisseur"}
                      </option>
                    ))}
                </select>
              )}
            </li>
          ))}
        </ol>
        <button
          type="button"
          className="btn btn-secondary btn-sm mt-4"
          disabled={draft.items.length >= 20}
          onClick={() =>
            set({ items: [...draft.items, { label: "", quantity: 1, variant_ids: [] }] })
          }
        >
          Ajouter un emplacement
        </button>
      </section>

      <section className="card grid gap-4 p-5 sm:grid-cols-3 sm:p-6">
        <h2 className="titre-section sm:col-span-3">Prix</h2>
        <div>
          <label htmlFor="mode-prix" className="label">
            Mode
          </label>
          <select
            id="mode-prix"
            value={draft.pricing}
            onChange={(e) => set({ pricing: e.target.value as BundleDraft["pricing"] })}
            className="input"
          >
            <option value="PERCENT_OFF">Remise sur la somme des articles</option>
            <option value="FIXED">Prix fixe</option>
          </select>
        </div>
        {fixed ? (
          <Field
            label="Prix de l’ensemble"
            name="fixed_price"
            inputMode="decimal"
            required
            value={draft.fixed_price ?? ""}
            onChange={(e) => set({ fixed_price: e.target.value })}
          />
        ) : (
          <Field
            label="Remise (%)"
            name="discount_percent"
            inputMode="decimal"
            required
            value={draft.discount_percent}
            onChange={(e) => set({ discount_percent: e.target.value })}
          />
        )}
        <div>
          <label htmlFor="devise-ensemble" className="label">
            Devise
          </label>
          <select
            id="devise-ensemble"
            value={draft.currency}
            onChange={(e) => set({ currency: e.target.value })}
            className="input"
          >
            <option>CAD</option>
            <option>USD</option>
          </select>
        </div>
      </section>

      <section className="card p-5 sm:p-6">
        <h2 className="titre-section">Emballage et cartes</h2>
        {options.length === 0 && (
          <p className="mt-2 text-sm text-muted">
            Aucune option enregistrée. Elles s’ajoutent dans la fiche de chaque fournisseur.
          </p>
        )}
        <ul className="mt-3 space-y-3">
          {options.map((option) => {
            const row = draft.packaging.find((p) => p.option_id === option.id);
            return (
              <li key={option.id} className="rounded-control border border-line p-4 text-sm">
                <label className="flex items-start gap-3">
                  <input
                    type="checkbox"
                    className="mt-0.5 size-5 shrink-0"
                    checked={Boolean(row)}
                    onChange={(e) =>
                      set({
                        packaging: e.target.checked
                          ? [
                              ...draft.packaging,
                              {
                                option_id: option.id,
                                label: CAPABILITIES[option.capability],
                                price: "0",
                                included: false,
                              },
                            ]
                          : draft.packaging.filter((p) => p.option_id !== option.id),
                      })
                    }
                  />
                  <span>
                    <span className="font-semibold">
                      {CAPABILITIES[option.capability]}, {option.supplier}
                    </span>
                    <span className="block text-muted">
                      {PACKAGING_STATUS[option.status]}. Coût :{" "}
                      {option.unit_price ? `${option.unit_price} ${option.currency}` : "inconnu"}
                    </span>
                  </span>
                </label>
                {row && (
                  <div className="mt-3 flex flex-wrap items-end gap-3">
                    <label className="min-w-0 flex-1 basis-48 font-semibold">
                      Nom montré au client
                      <input
                        value={row.label}
                        maxLength={100}
                        required
                        onChange={(e) => setPackaging(option.id, { label: e.target.value })}
                        className="input mt-1.5 font-normal"
                      />
                    </label>
                    <label className="font-semibold">
                      Prix client ({draft.currency})
                      <input
                        value={row.price}
                        inputMode="decimal"
                        required
                        onChange={(e) => setPackaging(option.id, { price: e.target.value })}
                        className="input mt-1.5 block !w-32 font-normal"
                      />
                    </label>
                    <label className="flex min-h-11 items-center gap-2">
                      <input
                        type="checkbox"
                        checked={row.included}
                        onChange={(e) => setPackaging(option.id, { included: e.target.checked })}
                      />
                      Toujours inclus
                    </label>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      <SubmitButton disabled={!complete || draft.destination_countries.length === 0}>
        {id ? "Enregistrer" : "Créer le brouillon"}
      </SubmitButton>
    </form>
  );
}
