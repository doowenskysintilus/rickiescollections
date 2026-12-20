// Turns a list of variants (one per combination) into the questions a shopper answers:
// "Longueur ?", "Couleur ?"... Only the characteristics that differ become a question.

export interface Choosable {
  id: number;
  name: string;
  in_stock: boolean;
  title?: string; // bundles: the choice may be another product
  texture?: string | null;
  length_inches?: number | null;
  color?: string | null;
  volume_ml?: string | null;
  attributes?: Partial<Record<string, string>>;
  options_en?: Record<string, string>;
}

export interface Dimension {
  key: string;
  label: string;
  values: string[];
}

export const LABELS: [key: string, label: string][] = [
  ["title", "Article"],
  ["length", "Longueur"],
  ["texture", "Texture"],
  ["color", "Couleur"],
  ["shade", "Teinte"],
  ["size", "Taille"],
  ["width", "Largeur"],
  ["volume", "Contenance"],
  ["finish", "Fini"],
  ["formulation", "Formule"],
  ["skin_tone", "Carnation"],
];

/** A characteristic some variants lack. */
export const NONE = "";

export function optionsOf(v: Choosable): Record<string, string> {
  const options: Record<string, string> = { name: v.name };
  if (v.title) options.title = v.title;
  if (v.length_inches) options.length = `${v.length_inches} po`;
  if (v.texture) options.texture = v.texture;
  if (v.color) options.color = v.color;
  if (v.volume_ml) options.volume = `${v.volume_ml.replace(".", ",")} ml`;
  for (const [key, value] of Object.entries(v.attributes ?? {})) if (value) options[key] = value;
  return options;
}

/** Search parameter of a product page holding the chosen colour. */
export const COLOR_PARAM = "couleur";

/** The colour a photo can be tagged with: the colour, else the makeup shade. */
export function colorOf(v: Choosable): string | null {
  return v.color || v.attributes?.shade || null;
}

export const sameColor = (a: string | null | undefined, b: string | null | undefined) =>
  Boolean(a && b && a.trim().toLowerCase() === b.trim().toLowerCase());

const unique = (values: string[]) => [...new Set(values)];

export function dimensions(items: Choosable[]): Dimension[] {
  const all = items.map(optionsOf);
  const dims = LABELS.flatMap(([key, label]) => {
    const values = unique(all.map((o) => o[key] ?? NONE));
    return values.length > 1 ? [{ key, label, values }] : [];
  });
  // Two variants the questions cannot tell apart: let the shopper pick by name.
  const signature = (o: Record<string, string>) => dims.map((d) => o[d.key] ?? NONE).join("\u0000");
  if (items.length > 1 && new Set(all.map(signature)).size < items.length) {
    dims.push({ key: "name", label: "Option", values: unique(all.map((o) => o.name)) });
  }
  return dims;
}

const valueOf = (v: Choosable, key: string) => optionsOf(v)[key] ?? NONE;

/** The variant with `value` for `key` and, if it exists, the current answers to the others. */
export function exactly<T extends Choosable>(
  items: T[],
  dims: Dimension[],
  current: T,
  key: string,
  value: string,
): T | undefined {
  return items.find((v) =>
    dims.every((d) => valueOf(v, d.key) === (d.key === key ? value : valueOf(current, d.key))),
  );
}

/** Where a click on `value` leads: the exact combination, else the closest one, in stock first. */
export function pick<T extends Choosable>(
  items: T[],
  dims: Dimension[],
  current: T,
  key: string,
  value: string,
): T {
  const exact = exactly(items, dims, current, key, value);
  if (exact) return exact;
  const score = (v: T) =>
    dims.filter((d) => valueOf(v, d.key) === valueOf(current, d.key)).length * 2 +
    (v.in_stock ? 1 : 0);
  const candidates = items.filter((v) => valueOf(v, key) === value);
  return candidates.reduce((best, v) => (score(v) > score(best) ? v : best), candidates[0]);
}
