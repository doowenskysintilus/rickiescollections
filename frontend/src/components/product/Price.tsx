import { formatMoney } from "@/lib/format";

export function Price({
  price,
  compareAt,
  currency,
}: {
  price: string;
  compareAt: string | null;
  currency: string;
}) {
  return (
    <span className="tabular-nums">
      <span className={compareAt ? "font-bold text-prune" : "font-bold"}>
        {formatMoney(price, currency)}
      </span>
      {compareAt && (
        <s className="ml-2 text-[0.85em] font-normal text-muted">
          <span className="sr-only">Prix courant : </span>
          {formatMoney(compareAt, currency)}
        </s>
      )}
    </span>
  );
}
