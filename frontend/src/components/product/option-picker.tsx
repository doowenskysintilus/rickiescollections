"use client";

import { useId } from "react";

import {
  NONE,
  exactly,
  optionsOf,
  pick,
  type Choosable,
  type Dimension,
} from "@/lib/variant-options";

const label = (value: string) => value || "Standard";

/**
 * One row of chips per characteristic. Every chip stays clickable: a combination that does not
 * exist or is sold out is shown crossed out, and a click goes to the closest one.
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
  const id = useId();
  const answers = optionsOf(current);
  return (
    <div className="space-y-4">
      {dims.map((dim) => {
        const answer = answers[dim.key] ?? NONE;
        return (
          <fieldset key={dim.key}>
            <legend className="text-sm">
              <span className="font-semibold">{dim.label}</span>
              <span className="text-muted"> : {label(answer)}</span>
            </legend>
            <div className="mt-2 flex flex-wrap gap-2">
              {dim.values.map((value) => {
                const checked = value === answer;
                const usable = Boolean(exactly(items, dims, current, dim.key, value)?.in_stock);
                return (
                  <label
                    key={value || "none"}
                    className={`inline-flex min-h-11 cursor-pointer items-center rounded-control border px-3.5 py-2.5 text-sm transition-colors has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-prune ${
                      checked
                        ? "border-ebene bg-ebene font-semibold text-white"
                        : "border-line-fort bg-surface hover:border-ebene"
                    } ${usable ? "" : "line-through decoration-1"} ${
                      usable || checked ? "" : "text-muted"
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
                    {!usable && <span className="sr-only"> (indisponible)</span>}
                  </label>
                );
              })}
            </div>
          </fieldset>
        );
      })}
    </div>
  );
}
