import {
  AUDIENCES,
  CONCENTRATIONS,
  FAMILIES,
  INTENSITIES,
  OCCASIONS,
  SEASONS,
  type Fragrance,
} from "@/types/fragrance";

const NOTES = [
  ["top_notes", "Tête", "les premières minutes"],
  ["heart_notes", "Cœur", "les heures suivantes"],
  ["base_notes", "Fond", "ce qui reste sur la peau"],
] as const;

/** Only the facts on record: an unknown one is left out, never guessed. */
export function FragranceFacts({ fragrance }: { fragrance: Fragrance }) {
  const facts = [
    ["Concentration", fragrance.concentration && CONCENTRATIONS[fragrance.concentration]],
    ["Famille", fragrance.family && FAMILIES[fragrance.family]],
    ["Pour", fragrance.audience && AUDIENCES[fragrance.audience]],
    ["Intensité", fragrance.intensity && INTENSITIES[fragrance.intensity]],
    ["Occasions", fragrance.occasions.map((o) => OCCASIONS[o]).join(", ")],
    ["Saisons", fragrance.seasons.map((s) => SEASONS[s]).join(", ")],
  ].filter(([, value]) => value);
  const notes = NOTES.filter(([key]) => fragrance[key].length > 0);
  if (facts.length === 0 && notes.length === 0) return null;

  return (
    <section aria-labelledby="parfum" className="mt-8">
      <h2 id="parfum" className="titre-section">
        Le parfum
      </h2>
      {notes.length > 0 && (
        <dl className="mt-3 border-l-2 border-or pl-5">
          {notes.map(([key, label, when]) => (
            <div key={key} className="py-2">
              <dt className="text-sm text-muted">
                <span className="font-semibold text-ink">{label}</span>, {when}
              </dt>
              <dd className="mt-0.5 break-words font-display text-xl">
                {fragrance[key].join(", ")}
              </dd>
            </div>
          ))}
        </dl>
      )}
      {facts.length > 0 && (
        <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
          {facts.map(([label, value]) => (
            <div key={label}>
              <dt className="text-muted">{label}</dt>
              <dd className="font-medium">{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
