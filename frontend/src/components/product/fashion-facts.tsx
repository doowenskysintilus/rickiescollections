import { useT } from "#i18n";
import type { Translate } from "@/lib/i18n/core";
import {
  FASHION_AUDIENCES,
  FASHION_SEASONS,
  FITS,
  MATERIALS,
  SIZE_SYSTEMS,
  type Fashion,
} from "@/types/fashion";

export function country(code: string, t: Translate): string {
  try {
    return new Intl.DisplayNames([t.tag], { type: "region" }).of(code) ?? code;
  } catch {
    return code;
  }
}

/** Materials grouped by part: "Tige : cuir véritable 100 %". */
export function composition(fashion: Fashion, t: Translate): [string, string][] {
  const parts = new Map<string, string[]>();
  for (const line of fashion.composition) {
    const text = `${t.text(MATERIALS[line.material])}${line.percent ? ` ${line.percent} %` : ""}`;
    parts.set(line.part, [...(parts.get(line.part) ?? []), text]);
  }
  return [...parts].map(([part, materials]) => [part ? t.text(part) : t("Matière"), materials.join(", ")]);
}

/** Only the facts on record: an unknown one is left out, never guessed. */
export function FashionFacts({ fashion }: { fashion: Fashion }) {
  const t = useT();
  const facts = [
    ...composition(fashion, t),
    [t("Pour"), fashion.audience && t.text(FASHION_AUDIENCES[fashion.audience])],
    [t("Coupe"), fashion.fit && t.text(FITS[fashion.fit])],
    [t("Tailles"), fashion.size_system && t.text(SIZE_SYSTEMS[fashion.size_system])],
    [t("Fabriqué en"), fashion.origin_country && country(fashion.origin_country, t)],
    [t("Fermeture"), fashion.closure],
    [t("Compartiments"), fashion.compartments?.toString()],
    [
      t("Bandoulière"),
      fashion.strap_drop_mm && `${(fashion.strap_drop_mm / 10).toLocaleString(t.tag)} cm`,
    ],
    [t("Saisons"), fashion.seasons.map((s) => t.text(FASHION_SEASONS[s])).join(", ")],
  ].filter((fact): fact is [string, string] => Boolean(fact[1]));
  if (facts.length === 0 && !fashion.care) return null;

  return (
    <section aria-labelledby="mode" className="mt-8">
      <h2 id="mode" className="titre-section">
        {t("Matières et entretien")}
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
          <span className="text-muted">{t("Entretien :")}{" "}</span>
          {fashion.care}
        </p>
      )}
    </section>
  );
}
