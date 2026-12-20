"use client";

import { useState } from "react";

import { useT } from "#i18n";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { chooseReward } from "@/features/seller/actions";
import type { Reward } from "@/types/rewards";

export interface GiftArticle {
  variant_id: number;
  title: string;
  name: string;
  price: string;
  image_url: string | null;
}

const cents = (amount: string) => Math.round(Number(amount) * 100);
const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** Articles up to the value of the gift; what is left goes to cash. */
export function GiftPicker({ reward, items }: { reward: Reward; items: GiftArticle[] }) {
  const t = useT();
  const [chosen, setChosen] = useState<number[]>([]);
  const [search, setSearch] = useState("");
  const money = (value: number) => t.money((value / 100).toFixed(2), reward.currency);

  const worth = cents(reward.articles);
  const total = items
    .filter((item) => chosen.includes(item.variant_id))
    .reduce((sum, item) => sum + cents(item.price), 0);
  const left = worth - total;
  const cash = Math.min(
    cents(reward.cash),
    Math.round((left * Number(reward.article_share)) / 100),
  );
  const wanted = plain(search.trim());
  const shown = items.filter((item) =>
    plain(`${item.title} ${t.variant(item.name)}`).includes(wanted),
  );

  return (
    <form action={chooseReward}>
      <input type="hidden" name="reward_id" value={reward.id} />
      {chosen.map((id) => (
        <input key={id} type="hidden" name="variant_ids" value={id} />
      ))}
      <label htmlFor="recherche-cadeau" className="label">
        {t("Chercher un article")}
      </label>
      <input
        id="recherche-cadeau"
        type="search"
        autoComplete="off"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        onKeyDown={(event) => event.key === "Enter" && event.preventDefault()}
        className="input"
      />
      <p role="status" className="mt-2 text-sm text-muted">
        {t("{0} article{1}", shown.length, shown.length > 1 ? "s" : "")}
      </p>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {shown.map((item) => {
          const checked = chosen.includes(item.variant_id);
          const tooDear = !checked && cents(item.price) > left;
          return (
            <li key={item.variant_id}>
              <label
                className={`flex h-full items-center gap-3 rounded-control border p-3 ${
                  checked
                    ? "cursor-pointer border-prune bg-prune-pale"
                    : tooDear
                      ? "border-line text-muted"
                      : "cursor-pointer border-line-fort hover:border-prune"
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={tooDear}
                  onChange={() =>
                    setChosen((before) =>
                      checked
                        ? before.filter((id) => id !== item.variant_id)
                        : [...before, item.variant_id],
                    )
                  }
                  className="size-5 shrink-0"
                />
                {item.image_url && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={item.image_url}
                    alt=""
                    width={48}
                    height={60}
                    loading="lazy"
                    className="h-15 w-12 shrink-0 rounded-control bg-prune-pale object-cover"
                  />
                )}
                <span className="min-w-0 flex-1">
                  <span className="block break-words font-semibold">{item.title}</span>
                  <span className="block break-words text-sm text-muted">
                    {t.variant(item.name)}
                  </span>
                  <span className="block text-sm tabular-nums">
                    {money(cents(item.price))}
                    {tooDear && ` (${t("dépasse ce qu’il vous reste")})`}
                  </span>
                </span>
              </label>
            </li>
          );
        })}
      </ul>

      <div className="sticky bottom-3 mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-card border border-line-fort bg-surface p-4 shadow-lg">
        <p aria-live="polite" className="min-w-0 flex-1 basis-56 text-sm tabular-nums">
          <span className="block text-base font-bold">
            {t("{0} d’articles sur {1}", money(total), money(worth))}
          </span>
          <span className="text-muted">
            {chosen.length > 0
              ? t("Le reste vous rapporte {0} en argent.", money(cash))
              : t("Cochez au moins un article.")}
          </span>
        </p>
        {chosen.length > 0 && (
          <ConfirmButton
            title={t("Prendre ces articles ?")}
            detail={t(
              "Vous recevrez {0} d’articles et {1} avec vos gains. Ce choix est définitif.",
              money(total),
              money(cash),
            )}
            className="btn btn-primary"
          >
            {t("Prendre ces articles")}
          </ConfirmButton>
        )}
      </div>
    </form>
  );
}
