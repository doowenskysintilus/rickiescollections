"use client";

import { useState } from "react";

import { MinusIcon, PlusIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";

/** Quantity stepper; the form is only sent with the update button. */
export function QuantityField({ id, initial }: { id: string; initial: number }) {
  const [value, setValue] = useState(String(initial));
  const step = (delta: number) =>
    setValue((current) => String(Math.min(20, Math.max(1, (Number(current) || 0) + delta))));
  const changed = value !== String(initial);

  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex items-center rounded-control border border-line-fort bg-surface">
        <button
          type="button"
          className="grid size-11 place-items-center disabled:opacity-35"
          aria-label="Diminuer la quantité"
          disabled={Number(value) <= 1}
          onClick={() => step(-1)}
        >
          <MinusIcon className="size-4" />
        </button>
        <label htmlFor={id} className="sr-only">
          Quantité
        </label>
        <input
          id={id}
          name="quantity"
          type="number"
          inputMode="numeric"
          min="0"
          max="20"
          autoComplete="off"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          className="h-11 w-12 bg-transparent text-center font-semibold tabular-nums [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none"
        />
        <button
          type="button"
          className="grid size-11 place-items-center disabled:opacity-35"
          aria-label="Augmenter la quantité"
          disabled={Number(value) >= 20}
          onClick={() => step(1)}
        >
          <PlusIcon className="size-4" />
        </button>
      </div>
      <SubmitButton className={`btn btn-sm ${changed ? "btn-primary" : "btn-ghost"}`}>
        Mettre à jour
      </SubmitButton>
    </div>
  );
}
