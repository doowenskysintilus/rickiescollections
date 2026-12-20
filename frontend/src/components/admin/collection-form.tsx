"use client";

import { useActionState, useState } from "react";

import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveCollection } from "@/features/admin/collection-actions";
import {
  COLLECTION_KINDS,
  type CollectionDraft,
  type CollectionKind,
  type ProductChoice,
} from "@/types/collections";

const EMPTY: CollectionDraft = {
  kind: "LOOK",
  title: "",
  slug: "",
  description: "",
  image_url: null,
  items: [],
};
const STATUS: Record<string, string> = {
  PUBLISHED: "publié",
  DRAFT: "brouillon, caché en boutique",
  PENDING_REVIEW: "en revue, caché en boutique",
  ARCHIVED: "archivé, caché en boutique",
};
const slugify = (title: string) =>
  title
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

export function CollectionForm({
  id,
  initial,
  products,
}: {
  id?: number;
  initial?: CollectionDraft;
  products: ProductChoice[];
}) {
  const [draft, setDraft] = useState(initial ?? EMPTY);
  const [code, action] = useActionState(saveCollection, "");
  const set = (changes: Partial<CollectionDraft>) => setDraft((old) => ({ ...old, ...changes }));
  const byId = new Map(products.map((p) => [p.id, p]));
  const taken = new Set(draft.items.map((item) => item.product_id));
  const look = draft.kind === "LOOK";
  const limit = look ? 12 : 60;
  const move = (from: number, to: number) => {
    const items = [...draft.items];
    [items[from], items[to]] = [items[to], items[from]];
    set({ items });
  };
  const payload = { ...draft, image_url: draft.image_url || null };

  return (
    <form action={action} className="space-y-6">
      {code &&
        (code === "validation_error" ? (
          <p role="alert" className="rounded-control bg-danger-pale px-4 py-3 text-sm text-danger">
            Vérifiez le titre, l’adresse web, l’adresse de l’image et ajoutez au moins un article.
          </p>
        ) : (
          <Notice code={code} />
        ))}
      {id && <input type="hidden" name="id" value={id} />}
      <input type="hidden" name="payload" value={JSON.stringify(payload)} />

      <section className="card grid gap-4 p-5 sm:grid-cols-2 sm:p-6">
        <fieldset className="sm:col-span-2">
          <legend className="label">Type</legend>
          <div className="flex flex-wrap gap-5 text-sm">
            {(Object.keys(COLLECTION_KINDS) as CollectionKind[]).map((kind) => (
              <label key={kind} className="flex min-h-11 items-center gap-2">
                <input
                  type="radio"
                  name="kind"
                  checked={draft.kind === kind}
                  onChange={() => set({ kind })}
                />
                {kind === "LOOK"
                  ? "Look : des pièces portées ensemble (12 au plus)"
                  : "Collection : un style ou une saison"}
              </label>
            ))}
          </div>
        </fieldset>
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
            hint="Sans image, la carte montre la photo du premier article publié."
            onChange={(e) => set({ image_url: e.target.value })}
          />
        </div>
      </section>

      <section className="card p-5 sm:p-6">
        <h2 className="titre-section">{look ? "Pièces du look" : "Articles"}</h2>
        <p className="mt-1 text-sm text-muted">
          {look
            ? "Le client achète le look entier ou seulement certaines pièces, chacune à son prix. "
            : ""}
          Un article non publié reste caché en boutique.
        </p>
        {draft.items.length > 0 && (
          <ol className="mt-4 space-y-3">
            {draft.items.map((item, i) => {
              const product = byId.get(item.product_id);
              return (
                <li
                  key={item.product_id}
                  className="flex flex-wrap items-end gap-3 rounded-control border border-line p-3"
                >
                  <div className="min-w-0 flex-1 basis-56">
                    <p className="font-semibold">{product?.title ?? `Article n° ${item.product_id}`}</p>
                    <p className="text-sm text-muted">
                      {product ? `${product.brand}, ${STATUS[product.status] ?? product.status}` : "Supprimé"}
                    </p>
                  </div>
                  {look && (
                    <label className="w-full text-sm font-semibold sm:w-auto sm:basis-40">
                      Rôle dans le look
                      <input
                        value={item.label}
                        maxLength={60}
                        placeholder="Robe, sac…"
                        onChange={(e) =>
                          set({
                            items: draft.items.map((x, k) =>
                              k === i ? { ...x, label: e.target.value } : x,
                            ),
                          })
                        }
                        className="input mt-1.5 font-normal"
                      />
                    </label>
                  )}
                  <div className="flex gap-1">
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      disabled={i === 0}
                      onClick={() => move(i, i - 1)}
                    >
                      Monter<span className="sr-only"> {product?.title}</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      disabled={i === draft.items.length - 1}
                      onClick={() => move(i, i + 1)}
                    >
                      Descendre<span className="sr-only"> {product?.title}</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={() => set({ items: draft.items.filter((_, k) => k !== i) })}
                    >
                      Retirer<span className="sr-only"> {product?.title}</span>
                    </button>
                  </div>
                </li>
              );
            })}
          </ol>
        )}
        <div className="mt-4">
          <label htmlFor="ajout-article" className="label">
            Ajouter un article
          </label>
          <select
            id="ajout-article"
            value=""
            disabled={draft.items.length >= limit}
            onChange={(e) =>
              set({ items: [...draft.items, { product_id: Number(e.target.value), label: "" }] })
            }
            className="input"
          >
            <option value="">
              {draft.items.length >= limit ? `${limit} articles au plus` : "Choisir un article…"}
            </option>
            {products
              .filter((p) => !taken.has(p.id))
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title} ({p.brand}
                  {p.status === "PUBLISHED" ? "" : ", non publié"})
                </option>
              ))}
          </select>
        </div>
      </section>

      <SubmitButton className="btn btn-primary" disabled={draft.items.length === 0}>
        Enregistrer
      </SubmitButton>
    </form>
  );
}
