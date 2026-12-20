import { useT } from "#i18n";

export function Price({
  price,
  compareAt,
  currency,
}: {
  price: string;
  compareAt: string | null;
  currency: string;
}) {
  const t = useT();
  return (
    <span className="tabular-nums">
      <span className={compareAt ? "font-bold text-prune" : "font-bold"}>
        {t.money(price, currency)}
      </span>
      {compareAt && (
        <s className="ml-2 text-[0.85em] font-normal text-muted">
          <span className="sr-only">{t("Prix courant :")}{" "}</span>
          {t.money(compareAt, currency)}
        </s>
      )}
    </span>
  );
}
