import { useT } from "#i18n";
import type { SellerRules } from "@/types/rewards";

/** Every class with what it asks for and what it gives. */
export function ClassTable({
  rules,
  caption,
  current,
}: {
  rules: SellerRules;
  caption: string;
  current?: string;
}) {
  const t = useT();
  const money = (value: string) => t.money(value, rules.currency);
  return (
    <div className="card overflow-x-auto">
      <table className="w-full min-w-[34rem] text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="border-b border-line text-left text-muted">
          <tr>
            <th scope="col" className="px-4 py-3 font-semibold">
              {t("Classe")}
            </th>
            <th scope="col" className="px-4 py-3 text-right font-semibold">
              {t("Commandes")}
            </th>
            <th scope="col" className="px-4 py-3 text-right font-semibold">
              {t("Ventes")}
            </th>
            <th scope="col" className="px-4 py-3 text-right font-semibold">
              {t("Commission")}
            </th>
            <th scope="col" className="px-4 py-3 text-right font-semibold">
              {t("Cadeau")}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rules.classes.map((row) => (
            <tr key={row.class_name} className={row.class_name === current ? "bg-prune-pale" : ""}>
              <th scope="row" className="px-4 py-3 text-left font-semibold">
                {row.class_name}
                {row.class_name === current && (
                  <span className="block text-xs font-normal text-prune">{t("Votre classe")}</span>
                )}
              </th>
              <td className="px-4 py-3 text-right tabular-nums">{row.orders}</td>
              <td className="px-4 py-3 text-right tabular-nums">{money(row.revenue)}</td>
              <td className="px-4 py-3 text-right tabular-nums">
                {t("{0} %", Number(row.commission).toLocaleString(t.tag))}
              </td>
              <td className="px-4 py-3 text-right tabular-nums">
                {Number(row.gift_max) > 0
                  ? t("{0} à {1}", money(row.gift_min), money(row.gift_max))
                  : t("Aucun")}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
