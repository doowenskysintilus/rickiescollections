"use client";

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
  return (
    <div className="flex items-center gap-2">
      <label htmlFor="tri" className="shrink-0 text-sm font-semibold">
        Trier par
      </label>
      <select
        id="tri"
        name="sort"
        form={form}
        defaultValue={value}
        key={value}
        className="input !w-auto"
        onChange={(event) => event.currentTarget.form?.requestSubmit()}
      >
        {searching && <option value="">Pertinence</option>}
        <option value={searching ? "recent" : ""}>Nouveautés</option>
        <option value="price_asc">Prix croissant</option>
        <option value="price_desc">Prix décroissant</option>
        <option value="popular">Les plus vendus</option>
      </select>
    </div>
  );
}
