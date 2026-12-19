"use client";

import { useState } from "react";

import { SubmitButton } from "@/components/ui/submit-button";
import { generateVariants } from "@/features/admin/product-actions";
import { slugify } from "@/lib/slug";

type Existing = {
  sku: string;
  texture: string | null;
  color: string | null;
  length_inches: number | null;
  attributes: Partial<Record<string, string>>;
};

type Combo = {
  length: number | null;
  color: string | null;
  size: string | null;
  shade: string | null;
  finish: string | null;
  width: string | null;
};
// Kept in the variant's attributes; length and colour have their own fields.
const ATTRIBUTE_AXES = ["size", "shade", "finish", "width"] as const;

const list = (value: string) => [
  ...new Set(
    value
      .split(",")
      .map((v) => v.trim())
      .filter(Boolean),
  ),
];
const key = (c: Combo) =>
  [c.length ?? "", c.color ?? "", c.size ?? "", c.shade ?? "", c.finish ?? "", c.width ?? ""]
    .join("|")
    .toLowerCase();
const nameOf = (c: Combo) =>
  [c.length && `${c.length} po`, c.color, c.shade, c.finish, c.size, c.width]
    .filter(Boolean)
    .join(", ");
const same = (values: (string | null | undefined)[]) =>
  values.length > 0 && values.every((v) => v && v === values[0]) ? values[0] : null;

/** What every existing variant shares (a texture, a finish...): the new ones get it too. */
function shared(existing: Existing[]) {
  const axes: readonly string[] = ATTRIBUTE_AXES;
  const keys = Object.keys(existing[0]?.attributes ?? {}).filter((k) => !axes.includes(k));
  const attributes = Object.fromEntries(
    keys.flatMap((k) => {
      const value = same(existing.map((v) => v.attributes[k]));
      return value ? [[k, value]] : [];
    }),
  );
  return { texture: same(existing.map((v) => v.texture)), attributes };
}

/** Every length x colour x shade x finish x size x width, ticked by default; the ones the supplier lacks are unticked. */
export function VariantGenerator({
  productId,
  currency,
  existing,
}: {
  productId: number;
  currency: string;
  existing: Existing[];
}) {
  const [colors, setColors] = useState("");
  const [lengths, setLengths] = useState("");
  const [sizes, setSizes] = useState("");
  const [shades, setShades] = useState("");
  const [finishes, setFinishes] = useState("");
  const [widths, setWidths] = useState("");
  const [price, setPrice] = useState("");
  const [money, setMoney] = useState(currency);
  const [prefix, setPrefix] = useState(`p${productId}`);
  const [skipped, setSkipped] = useState<string[]>([]);

  const lengthValues = list(lengths).map(Number);
  const badLength = lengthValues.some((n) => !Number.isInteger(n) || n < 1 || n > 60);
  const axes = {
    length: lengthValues.length ? lengthValues : [null],
    color: list(colors).length ? list(colors) : [null],
    size: list(sizes).length ? list(sizes) : [null],
    shade: list(shades).length ? list(shades) : [null],
    finish: list(finishes).length ? list(finishes) : [null],
    width: list(widths).length ? list(widths) : [null],
  };
  const combos: Combo[] = axes.length.flatMap((length) =>
    axes.color.flatMap((color) =>
      axes.shade.flatMap((shade) =>
        axes.finish.flatMap((finish) =>
          axes.size.flatMap((size) =>
            axes.width.map((width) => ({ length, color, size, shade, finish, width })),
          ),
        ),
      ),
    ),
  );
  const known = new Set(
    existing.map((v) =>
      key({
        length: v.length_inches,
        color: v.color,
        size: v.attributes.size ?? null,
        shade: v.attributes.shade ?? null,
        finish: v.attributes.finish ?? null,
        width: v.attributes.width ?? null,
      }),
    ),
  );
  const rows = combos.filter((c) => nameOf(c)).map((c) => ({ ...c, exists: known.has(key(c)) }));
  const chosen = rows.filter((r) => !r.exists && !skipped.includes(key(r)));
  const common = shared(existing);
  const payload = chosen.map((c) => ({
    sku: [prefix, c.length, c.color, c.shade, c.finish, c.size, c.width]
      .filter(Boolean)
      .map((part) => slugify(String(part)))
      .join("-")
      .slice(0, 80),
    name: nameOf(c),
    price: price.replace(",", "."),
    currency: money,
    ...(common.texture ? { texture: common.texture } : {}),
    ...(c.length ? { length_inches: c.length } : {}),
    ...(c.color ? { color: c.color } : {}),
    attributes: {
      ...common.attributes,
      ...Object.fromEntries(ATTRIBUTE_AXES.flatMap((axis) => (c[axis] ? [[axis, c[axis]]] : []))),
    },
  }));
  const toggle = (k: string) =>
    setSkipped(skipped.includes(k) ? skipped.filter((s) => s !== k) : [...skipped, k]);
  const tooMany = chosen.length > 100;
  const ready = chosen.length > 0 && !tooMany && Number(price.replace(",", ".")) > 0 && !badLength;

  return (
    <form action={generateVariants} className="mt-3 space-y-4">
      <input type="hidden" name="product_id" value={productId} />
      <input type="hidden" name="variants" value={JSON.stringify(payload)} />
      <p className="text-sm text-muted">
        Séparez les valeurs par des virgules. Laissez vide ce qui ne change pas.
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        {(
          [
            ["gen-longueurs", "Longueurs (pouces)", lengths, setLengths, "14, 16, 18"],
            ["gen-couleurs", "Couleurs", colors, setColors, "noir, brun, 1B"],
            ["gen-tailles", "Tailles", sizes, setSizes, "S, M, L"],
            ["gen-teintes", "Teintes (maquillage)", shades, setShades, "110 ivoire, 220 beige"],
            ["gen-finis", "Finis", finishes, setFinishes, "mat, satiné"],
            ["gen-largeurs", "Largeurs (chaussures)", widths, setWidths, "normale, large"],
          ] as const
        ).map(([id, label, value, set, example]) => (
          <div key={id}>
            <label htmlFor={id} className="label">
              {label}
            </label>
            <input
              id={id}
              value={value}
              onChange={(e) => set(e.target.value)}
              placeholder={example}
              autoComplete="off"
              className="input"
            />
          </div>
        ))}
      </div>
      {badLength && (
        <p className="text-sm text-danger" role="alert">
          Les longueurs sont des pouces entiers, de 1 à 60.
        </p>
      )}
      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <label htmlFor="gen-prix" className="label">
            Prix de chaque combinaison
          </label>
          <input
            id="gen-prix"
            value={price}
            onChange={(e) => setPrice(e.target.value)}
            inputMode="decimal"
            className="input"
          />
        </div>
        <div>
          <label htmlFor="gen-devise" className="label">
            Devise
          </label>
          <select
            id="gen-devise"
            value={money}
            onChange={(e) => setMoney(e.target.value)}
            className="input"
          >
            <option>CAD</option>
            <option>USD</option>
          </select>
        </div>
        <div>
          <label htmlFor="gen-ref" className="label">
            Début des références
          </label>
          <input
            id="gen-ref"
            value={prefix}
            onChange={(e) => setPrefix(e.target.value.trim())}
            maxLength={40}
            className="input"
          />
        </div>
      </div>

      {rows.length > 0 && (
        <fieldset>
          <legend className="label">
            Combinaisons ({chosen.length} à créer sur {rows.length})
          </legend>
          <p className="text-sm text-muted">
            Décochez celles que le fournisseur n’a pas. Les prix se modifient ensuite un par un.
          </p>
          <ul className="mt-2 grid max-h-80 gap-1 overflow-y-auto sm:grid-cols-2">
            {rows.map((row) => (
              <li key={key(row)}>
                <label className="flex min-h-11 items-center gap-3 rounded-control px-2 hover:bg-canvas">
                  <input
                    type="checkbox"
                    checked={!row.exists && !skipped.includes(key(row))}
                    disabled={row.exists}
                    onChange={() => toggle(key(row))}
                    className="size-5 shrink-0"
                  />
                  <span className={row.exists ? "text-muted" : ""}>
                    {nameOf(row)}
                    {row.exists && " (existe déjà)"}
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </fieldset>
      )}
      {tooMany && (
        <p className="text-sm text-danger" role="alert">
          100 combinaisons au plus par envoi : décochez-en ou créez-les en plusieurs fois.
        </p>
      )}
      <p className="text-sm text-muted">
        Un article en vente est retiré de la boutique tant que le stock des nouveaux modèles n’est
        pas saisi. Remettez-le ensuite en vente.
      </p>
      <SubmitButton className="btn btn-secondary btn-sm" disabled={!ready}>
        Créer {chosen.length || ""} combinaison{chosen.length > 1 ? "s" : ""}
      </SubmitButton>
    </form>
  );
}
