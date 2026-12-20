import { useT } from "#i18n";
import Link from "@/components/ui/link";

/** Previous / next links that keep the current filters in the URL. */
export function Pagination({
  path,
  params,
  total,
  pageSize,
  anchor,
}: {
  path: string;
  params: Record<string, string>;
  total: number;
  pageSize: number;
  anchor?: string;
}) {
  const t = useT();
  const pages = Math.ceil(total / pageSize);
  if (pages <= 1) return null;
  const page = Math.min(Math.max(Number(params.page) || 1, 1), pages);
  const href = (target: number) =>
    `${path}?${new URLSearchParams({ ...params, page: String(target) })}${anchor ? `#${anchor}` : ""}`;

  return (
    <nav aria-label={t("Pagination")} className="mt-10 flex items-center justify-center gap-4">
      {page > 1 && (
        <Link href={href(page - 1)} className="btn btn-secondary btn-sm">
          {t("Précédent")}
        </Link>
      )}
      <p className="text-sm text-muted tabular-nums">
        {t("Page {0} sur {1}", page, pages)}
      </p>
      {page < pages && (
        <Link href={href(page + 1)} className="btn btn-secondary btn-sm">
          {t("Suivant")}
        </Link>
      )}
    </nav>
  );
}
