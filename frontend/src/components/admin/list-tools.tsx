import Link from "next/link";

import { SearchIcon } from "@/components/ui/icons";
import { LiveForm } from "@/components/ui/live-form";

export const PAGE_SIZE = 20;

/** The page of items asked in the URL; text matched without case or accents. */
export function pageOf<T>(
  items: T[],
  params: Record<string, string>,
  text: (item: T) => string,
  size = PAGE_SIZE,
): { rows: T[]; total: number } {
  const fold = (value: string) =>
    value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
  const wanted = fold(params.q ?? "").trim();
  const found = wanted ? items.filter((item) => fold(text(item)).includes(wanted)) : items;
  const pages = Math.max(1, Math.ceil(found.length / size));
  const page = Math.min(Math.max(Number(params.page) || 1, 1), pages);
  return { rows: found.slice((page - 1) * size, page * size), total: found.length };
}

type Filter = { name: string; label?: string; options: [string, string][] };

/**
 * A GET search over a list, with optional filter tabs: the URL holds the state, so the
 * page stays server-rendered and can be shared.
 */
export function ListTools({
  path,
  params,
  total,
  placeholder,
  filter,
}: {
  path: string;
  params: Record<string, string>;
  total: number;
  placeholder: string;
  filter?: Filter | Filter[];
}) {
  const filters = filter ? [filter].flat() : [];
  const keep = (changes: Record<string, string>) => {
    const next = new URLSearchParams({ ...params, ...changes });
    next.delete("page");
    for (const [key, value] of [...next]) if (!value) next.delete(key);
    return `${path}?${next}`;
  };
  return (
    <div className="mb-4 flex flex-wrap items-center gap-3">
      <LiveForm role="search" action={path} className="flex min-w-0 flex-1 basis-64 gap-2">
        {Object.entries(params)
          .filter(([key, value]) => value && !["q", "page", "m"].includes(key))
          .map(([key, value]) => (
            <input key={key} type="hidden" name={key} value={value} />
          ))}
        <label htmlFor={`recherche-${path}`} className="sr-only">
          Rechercher
        </label>
        <input
          id={`recherche-${path}`}
          name="q"
          type="search"
          defaultValue={params.q}
          placeholder={placeholder}
          autoComplete="off"
          className="input min-w-0 flex-1"
        />
        <button type="submit" className="btn btn-secondary shrink-0 !px-4" aria-label="Rechercher">
          <SearchIcon />
        </button>
      </LiveForm>
      {filters.map((filter) => (
        <nav key={filter.name} aria-label={filter.label ?? "Filtrer"} className="flex flex-wrap gap-1">
          {filter.options.map(([value, label]) => (
            <Link
              key={value || "tous"}
              href={keep({ [filter.name]: value })}
              aria-current={(params[filter.name] ?? "") === value ? "true" : undefined}
              className="rounded-full px-3 py-1.5 text-sm font-semibold text-muted transition-colors hover:text-ink aria-[current=true]:bg-ebene aria-[current=true]:text-white"
            >
              {label}
            </Link>
          ))}
        </nav>
      ))}
      <p className="w-full text-sm text-muted tabular-nums sm:w-auto">
        {total} {total > 1 ? "résultats" : "résultat"}
      </p>
    </div>
  );
}
