"use client";

import { useId } from "react";

import { useT } from "#i18n";
import {
  NONE,
  exactly,
  optionsOf,
  pick,
  type Choosable,
  type Dimension,
} from "@/lib/variant-options";

type State = "ok" | "sold_out" | "elsewhere";

/**
 * One row of chips per characteristic. Every chip stays clickable. Crossed out: that combination
 * is sold out. Dotted: it does not exist with the other choices, and a click changes them.
 */
export function OptionPicker<T extends Choosable>({
  items,
  dims,
  current,
  onChange,
}: {
  items: T[];
  dims: Dimension[];
  current: T;
  onChange: (next: T) => void;
}) {
  const t = useT();
  const english = Object.assign({}, ...items.map((item) => item.options_en));
  const label = (value: string) => (value ? t.variant(value, english) : t("Standard"));
  const id = useId();
  const answers = optionsOf(current);
  const states = new Set<State>();
  const rows = dims.map((dim) => ({
    dim,
    answer: answers[dim.key] ?? NONE,
    chips: dim.values.map((value) => {
      const target = exactly(items, dims, current, dim.key, value);
      const state: State = !target ? "elsewhere" : target.in_stock ? "ok" : "sold_out";
      states.add(state);
      return { value, state };
    }),
  }));

  return (
    <div className="space-y-4">
      {rows.map(({ dim, answer, chips }) => (
        <fieldset key={dim.key}>
          <legend className="text-sm">
            <span className="font-semibold">{t.text(dim.label)}</span>
            <span className="text-muted">{t(" : ")}{label(answer)}</span>
          </legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {chips.map(({ value, state }) => {
              const checked = value === answer;
              return (
                <label
                  key={value || "none"}
                  className={`inline-flex min-h-11 cursor-pointer items-center rounded-control border px-3.5 py-2.5 text-sm transition-colors has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-prune ${
                    checked
                      ? "border-ebene bg-ebene font-semibold text-white"
                      : state === "elsewhere"
                        ? "border-dashed border-line-fort bg-transparent text-muted hover:border-ebene"
                        : "border-line-fort bg-surface hover:border-ebene"
                  } ${state === "sold_out" ? "line-through decoration-1" : ""} ${
                    state === "sold_out" && !checked ? "text-muted" : ""
                  }`}
                >
                  <input
                    type="radio"
                    name={`${id}-${dim.key}`}
                    value={value}
                    checked={checked}
                    onChange={() => onChange(pick(items, dims, current, dim.key, value))}
                    className="sr-only"
                  />
                  {label(value)}
                  {state === "sold_out" && <span className="sr-only">{" "}{t("(épuisé)")}</span>}
                  {state === "elsewhere" && (
                    <span className="sr-only">{" "}{t("(change aussi un autre choix)")}</span>
                  )}
                </label>
              );
            })}
          </div>
        </fieldset>
      ))}
      {(states.has("sold_out") || states.has("elsewhere")) && (
        <p className="text-xs text-muted">
          {[
            states.has("sold_out") && t("Barré : épuisé."),
            states.has("elsewhere") &&
              t("En pointillés : n’existe pas avec vos autres choix, qui changeront."),
          ]
            .filter(Boolean)
            .join(" ")}
        </p>
      )}
    </div>
  );
}
