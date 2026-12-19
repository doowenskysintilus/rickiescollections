import {
  FASHION_AUDIENCES,
  FASHION_SEASONS,
  FITS,
  MATERIALS,
  SIZE_SYSTEMS,
  type Fashion,
} from "@/types/fashion";

const COUNTRIES = new Intl.DisplayNames(["fr-CA"], { type: "region" });

export function country(code: string): string {
  try {
    return COUNTRIES.of(code) ?? code;
  } catch {
    return code;
  }
}

/** Materials grouped by part: "Tige : cuir véritable 100 %". */
export function composition(fashion: Fashion): [string, string][] {
  const parts = new Map<string, string[]>();
  for (const line of fashion.composition) {
    const text = `${MATERIALS[line.material]}${line.percent ? ` ${line.percent} %` : ""}`;
    parts.set(line.part, [...(parts.get(line.part) ?? []), text]);
  }
  return [...parts].map(([part, materials]) => [part || "Matière", materials.join(", ")]);
}

/** Only the facts on record: an unknown one is left out, never guessed. */
export function FashionFacts({ fashion }: { fashion: Fashion }) {
  const facts = [
    ...composition(fashion),
    ["Pour", fashion.audience && FASHION_AUDIENCES[fashion.audience]],
    ["Coupe", fashion.fit && FITS[fashion.fit]],
    ["Tailles", fashion.size_system && SIZE_SYSTEMS[fashion.size_system]],
    ["Fabriqué en", fashion.origin_country && country(fashion.origin_country)],
    ["Fermeture", fashion.closure],
    ["Compartiments", fashion.compartments?.toString()],
    [
      "Bandoulière",
      fashion.strap_drop_mm && `${(fashion.strap_drop_mm / 10).toLocaleString("fr-CA")} cm`,
    ],
    ["Saisons", fashion.seasons.map((s) => FASHION_SEASONS[s]).join(", ")],
  ].filter((fact): fact is [string, string] => Boolean(fact[1]));
  if (facts.length === 0 && !fashion.care) return null;

  return (
    <section aria-labelledby="mode" className="mt-8">
      <h2 id="mode" className="titre-section">
        Matières et entretien
      </h2>
      {facts.length > 0 && (
        <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
          {facts.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-muted">{label}</dt>
              <dd className="break-words font-medium">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {fashion.care && (
        <p className="mt-4 max-w-prose text-sm">
          <span className="text-muted">Entretien : </span>
          {fashion.care}
        </p>
      )}
    </section>
  );
}
