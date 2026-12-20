import { useT } from "#i18n";
import type { SellerRules, Standing } from "@/types/rewards";

/** The seller's class, the way to the next one and the gift earned so far. */
export function StandingCard({ standing: s, rules }: { standing: Standing; rules: SellerRules }) {
  const t = useT();
  const money = (value: string) => t.money(value, s.currency);
  const place = rules.classes.findIndex((c) => c.class_name === s.class_name);
  const next = rules.classes[place + 1];
  const firstGift = rules.classes.find((c) => Number(c.gift_max) > 0);

  const missing = (left: { orders_left: number; revenue_left: string }) =>
    [
      left.orders_left > 0 &&
        t("{0} commande{1}", left.orders_left, left.orders_left > 1 ? "s" : ""),
      Number(left.revenue_left) > 0 && t("{0} de ventes", money(left.revenue_left)),
    ]
      .filter(Boolean)
      .join(t(" et "));
  const toKeep = s.keep ? missing(s.keep) : "";
  const toRise = s.next ? missing(s.next) : "";

  return (
    <section aria-labelledby="classe" className="card p-6 sm:p-8">
      <h2 id="classe" className="titre-section">
        {t("Ma classe")}
      </h2>
      <p className="mt-3 flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <span className="font-display text-4xl font-bold text-prune">{s.class_name}</span>
        <span className="text-muted">
          {t("jusqu’à {0} % de commission par article", Number(s.commission).toLocaleString(t.tag))}
        </span>
      </p>

      <ol className="mt-5 flex gap-1.5" aria-label={t("Les classes")}>
        {rules.classes.map((each, index) => (
          <li
            key={each.class_name}
            aria-current={index === place ? "step" : undefined}
            className="min-w-0 flex-1"
          >
            <span
              aria-hidden="true"
              className={`block h-2 rounded-full ${index <= place ? "bg-or" : "bg-line"}`}
            />
            <span
              className={`mt-1.5 block truncate text-xs max-sm:sr-only ${
                index === place ? "font-bold" : "text-muted"
              }`}
            >
              {each.class_name}
            </span>
          </li>
        ))}
      </ol>

      <h3 className="mt-7 font-semibold">
        {t("Ce trimestre, du {0} au {1}", t.day(s.start), t.day(s.end))}
      </h3>
      <dl className="mt-3 grid gap-4 sm:grid-cols-2">
        {[
          {
            label: t("Commandes"),
            done: s.orders,
            shown: String(s.orders),
            goal: next?.orders,
            goalShown: String(next?.orders),
          },
          {
            label: t("Ventes"),
            done: Number(s.revenue),
            shown: money(s.revenue),
            goal: next && Number(next.revenue),
            goalShown: next && money(next.revenue),
          },
        ].map((row) => (
          <div key={row.label}>
            <dt className="text-sm text-muted">{row.label}</dt>
            <dd className="tabular-nums">
              <span className="text-2xl font-bold">{row.shown}</span>
              {row.goal && (
                <>
                  <span className="text-muted">
                    {" "}
                    {t("sur {0} pour {1}", row.goalShown ?? "", next.class_name)}
                  </span>
                  <span aria-hidden="true" className="mt-2 block h-1.5 rounded-full bg-line">
                    <span
                      className="block h-1.5 rounded-full bg-prune"
                      style={{ width: `${Math.min(100, (row.done / row.goal) * 100)}%` }}
                    />
                  </span>
                </>
              )}
            </dd>
          </div>
        ))}
      </dl>

      <div className="mt-5 space-y-2 leading-relaxed">
        {s.refund_blocked && (
          <p className="rounded-control bg-alerte-pale px-4 py-3 text-sm text-alerte">
            {t(
              "Plus de {0} % de vos commandes ont été remboursées ce trimestre : vous ne pouvez pas monter de classe pour le moment.",
              Number(rules.max_refunded).toLocaleString(t.tag),
            )}
          </p>
        )}
        {s.next && toRise && (
          <p>
            {t(
              "Plus que {0} pour passer {1} et toucher jusqu’à {2} % par article.",
              toRise,
              s.next.class_name,
              Number(s.next.commission).toLocaleString(t.tag),
            )}
          </p>
        )}
        {s.next?.must_wait && (
          <p className="text-sm text-muted">
            {t(
              "La classe {0} s’atteint après un trimestre commencé dans la classe {1}.",
              s.next.class_name,
              s.class_name,
            )}
          </p>
        )}
        {s.next && !toRise && !s.next.must_wait && !s.refund_blocked && (
          <p>
            {t(
              "Vous avez atteint les minimums de la classe {0}. Le changement se fait chaque nuit.",
              s.next.class_name,
            )}
          </p>
        )}
        {s.keep && (
          <p className="text-sm text-muted">
            {toKeep
              ? t(
                  "Pour rester {0} : encore {1} avant le {2}. La vérification se fait le {3}.",
                  s.class_name,
                  toKeep,
                  t.day(s.end),
                  t.day(s.checked_on),
                )
              : t("Vous avez de quoi rester {0} au prochain trimestre.", s.class_name)}
          </p>
        )}
      </div>

      <div className="mt-6 border-t border-line pt-6">
        <h3 className="font-semibold">{t("Mon cadeau de ce trimestre")}</h3>
        {s.gift ? (
          <>
            <p className="mt-2">
              <span className="text-2xl font-bold tabular-nums">{money(s.gift.cash)}</span>
              <span className="text-muted">
                {" "}
                {t("en argent, ou {0} d’articles de la boutique", money(s.gift.articles))}
              </span>
            </p>
            <details className="mt-3 text-sm">
              <summary className="font-semibold">{t("Voir le calcul")}</summary>
              <dl className="mt-3 max-w-md space-y-1.5 tabular-nums">
                {[
                  [t("Minimum de la classe {0}", s.gift.class_name), s.gift.base],
                  [
                    t(
                      "{0} % des ventes au-dessus du minimum",
                      Number(rules.revenue_bonus).toLocaleString(t.tag),
                    ),
                    s.gift.revenue_bonus,
                  ],
                  [
                    t(
                      "{0} par article de {1} ou plus, au-dessus du minimum",
                      money(rules.item_bonus),
                      money(rules.item_price),
                    ),
                    s.gift.item_bonus,
                  ],
                ].map(([label, amount]) => (
                  <div key={label} className="flex justify-between gap-4">
                    <dt className="text-muted">{label}</dt>
                    <dd>{money(amount)}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-muted">
                {t("Au plus {0} dans cette classe.", money(s.gift.largest))}
              </p>
            </details>
            <p className="mt-3 text-sm text-muted">
              {t(
                "Le montant peut encore changer. Après les retours, la boutique le confirme à partir du {0}.",
                t.day(s.checked_on),
              )}
            </p>
          </>
        ) : (
          firstGift && (
            <p className="mt-2 text-muted">
              {t("Pas encore de cadeau : il commence à la classe {0}.", firstGift.class_name)}
            </p>
          )
        )}
      </div>
    </section>
  );
}
