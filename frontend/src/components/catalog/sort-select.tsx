import { useT } from "#i18n";

/** Belongs to the filter form, so changing the order keeps every filter. */
export function SortSelect({
  form,
  value,
  searching,
}: {
  form: string;
  value: string;
  searching: boolean;
}) {
  const t = useT();
  return (
    <div className="flex items-center gap-2">
      <label htmlFor="tri" className="shrink-0 text-sm font-semibold">
        {t("Trier par")}
      </label>
      <select
        id="tri"
        name="sort"
        form={form}
        defaultValue={value}
        className="input !w-auto"
      >
        {searching && <option value="">{t("Pertinence")}</option>}
        <option value={searching ? "recent" : ""}>{t("Nouveautés")}</option>
        <option value="price_asc">{t("Prix croissant")}</option>
        <option value="price_desc">{t("Prix décroissant")}</option>
        <option value="popular">{t("Les plus vendus")}</option>
      </select>
    </div>
  );
}
