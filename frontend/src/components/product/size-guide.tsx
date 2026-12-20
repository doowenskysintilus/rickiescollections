import { useT } from "#i18n";
import { GUIDE_COLUMNS, SIZE_SYSTEMS, type SizeGuide } from "@/types/fashion";

/** The brand's own guide, only the columns it gives: never a universal conversion. */
export function SizeGuideTable({ guide, brand }: { guide: SizeGuide; brand: string }) {
  const t = useT();
  const columns = GUIDE_COLUMNS.filter(([key]) => guide.rows.some((row) => row[key]));
  const link = /^https?:\/\//.test(guide.source);

  return (
    <details className="mt-6 rounded-card border border-line bg-surface p-4">
      <summary className="lien cursor-pointer py-1 font-semibold">{t("Guide des tailles")}</summary>
      <p className="mt-2 text-sm text-muted">
        {t("Tailles de {0} pour la catégorie {1}, système {2}. Une autre marque peut tailler autrement.", brand, guide.category, t.text(SIZE_SYSTEMS[guide.size_system]))}
      </p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-max text-left text-sm">
          <caption className="sr-only">{t("Guide des tailles de {0}", brand)}</caption>
          <thead>
            <tr className="border-b border-line">
              <th scope="col" className="py-2 pr-4 font-semibold">
                {t("Taille")}
              </th>
              {columns.map(([key, label]) => (
                <th key={key} scope="col" className="py-2 pr-4 font-semibold">
                  {t.text(label)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {guide.rows.map((row) => (
              <tr key={row.size} className="border-b border-line last:border-0">
                <th scope="row" className="py-2 pr-4 font-medium">
                  {row.size}
                </th>
                {columns.map(([key]) => (
                  <td key={key} className="py-2 pr-4 tabular-nums">
                    {(t.locale === "fr" ? row[key]?.replace(".", ",") : row[key]) ?? "—"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {guide.notes && <p className="mt-3 max-w-prose text-sm">{guide.notes}</p>}
      <p className="mt-3 text-xs text-muted">
        {t("Source :")}{" "}
        {link ? (
          <a href={guide.source} className="lien break-all" rel="noopener noreferrer nofollow">
            {t("guide publié par la marque")}
          </a>
        ) : t.locale === "en" ? (
          t("guide publié par la marque")
        ) : (
          guide.source
        )}
      </p>
    </details>
  );
}
