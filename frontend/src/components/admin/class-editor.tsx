"use client";

import { useState } from "react";

import { ConfirmButton } from "@/components/ui/confirm-button";
import { saveClasses } from "@/features/seller/actions";

interface ClassRow {
  key: number | null;
  name: string;
  name_en: string;
  orders: number | string;
  revenue: string;
  commission: string;
  gift_min: string;
  gift_max: string;
  gradual: boolean;
}

export interface Program {
  classes: ClassRow[];
  commission_cap: string;
  max_refunded: string;
  revenue_bonus: string;
  item_bonus: string;
  item_price: string;
  article_share: string;
}

const FIELDS = [
  ["name", "Nom en français", "text"],
  ["name_en", "Nom en anglais", "text"],
  ["orders", "Commandes minimum", "numeric"],
  ["revenue", "Ventes minimum ($)", "decimal"],
  ["commission", "Commission (%)", "decimal"],
  ["gift_min", "Cadeau minimum ($)", "decimal"],
  ["gift_max", "Cadeau maximum ($)", "decimal"],
] as const;
const PATTERN = { text: undefined, numeric: "\\d+", decimal: "\\d+([.,]\\d{1,2})?" };

const FIGURES = [
  [
    "commission_cap",
    "Part maximale de la commission (%)",
    "De ce que l’article vous laisse après le fournisseur, la livraison et les frais.",
  ],
  [
    "max_refunded",
    "Remboursements tolérés (%)",
    "Au-delà, le vendeur ne monte pas et un avertissement s’affiche dans Vendeurs.",
  ],
  [
    "revenue_bonus",
    "Cadeau : part des ventes (%)",
    "Des ventes au-dessus du minimum de la classe.",
  ],
  [
    "item_bonus",
    "Cadeau : montant par article ($)",
    "Pour chaque article au-delà du nombre de commandes minimum.",
  ],
  [
    "item_price",
    "Prix minimum d’un article compté ($)",
    "Un article moins cher n’augmente pas le cadeau.",
  ],
  [
    "article_share",
    "Argent par rapport aux articles (%)",
    "À 60 %, un cadeau de 60 $ en argent vaut 100 $ d’articles.",
  ],
] as const;

const number = (value: string | number) => String(value).trim().replace(",", ".");

/** All the rules in one form, sent together. */
export function ClassEditor({ program, startsOn }: { program: Program; startsOn: string }) {
  const [rows, setRows] = useState(() => program.classes.map((row, id) => ({ ...row, id })));
  const [figures, setFigures] = useState(program);

  const change = (id: number, values: Partial<ClassRow>) =>
    setRows((before) => before.map((row) => (row.id === id ? { ...row, ...values } : row)));
  const add = () =>
    setRows((before) => {
      const top = before[before.length - 1];
      return [
        ...before,
        {
          id: Math.max(...before.map((row) => row.id)) + 1,
          key: null,
          name: "",
          name_en: "",
          orders: "",
          revenue: "",
          commission: top.commission,
          gift_min: top.gift_max,
          gift_max: "",
          gradual: true,
        },
      ];
    });

  const rules = {
    ...Object.fromEntries(FIGURES.map(([key]) => [key, number(figures[key])])),
    classes: rows.map(({ id, ...row }) => ({
      ...row,
      orders: number(row.orders),
      revenue: number(row.revenue),
      commission: number(row.commission),
      gift_min: number(row.gift_min),
      gift_max: number(row.gift_max),
    })),
  };

  return (
    <form action={saveClasses} className="space-y-6">
      <input type="hidden" name="rules" value={JSON.stringify(rules)} />
      <ol className="space-y-4">
        {rows.map((row, index) => (
          <li key={row.id}>
            <fieldset className="card p-4 sm:p-5">
              <legend className="sr-only">{`Classe ${index + 1}`}</legend>
              <div className="mb-4 flex items-center justify-between gap-3">
                <p className="min-w-0 break-words text-lg font-semibold">
                  {index + 1}. {row.name || "Nouvelle classe"}
                </p>
                {index > 0 && (
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => setRows((before) => before.filter((r) => r.id !== row.id))}
                  >
                    Supprimer<span className="sr-only"> {row.name}</span>
                  </button>
                )}
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {FIELDS.map(([field, label, kind]) => (
                  <label key={field} className="text-sm font-semibold">
                    {label}
                    <input
                      value={row[field]}
                      onChange={(event) => change(row.id, { [field]: event.target.value })}
                      inputMode={kind}
                      pattern={PATTERN[kind]}
                      maxLength={kind === "text" ? 40 : 12}
                      readOnly={index === 0 && (field === "orders" || field === "revenue")}
                      required
                      autoComplete="off"
                      className="input mt-1.5 tabular-nums read-only:!bg-canvas read-only:!text-muted"
                    />
                  </label>
                ))}
              </div>
              {index > 0 && (
                <label className="mt-4 flex items-start gap-3 text-sm">
                  <input
                    type="checkbox"
                    checked={row.gradual}
                    onChange={(event) => change(row.id, { gradual: event.target.checked })}
                    className="mt-0.5 size-5 shrink-0"
                  />
                  Il faut avoir commencé le trimestre dans la classe juste en dessous
                </label>
              )}
            </fieldset>
          </li>
        ))}
      </ol>
      {rows.length < 12 && (
        <button type="button" className="btn btn-secondary" onClick={add}>
          Ajouter une classe
        </button>
      )}

      <fieldset className="card p-4 sm:p-5">
        <legend className="sr-only">Calculs</legend>
        <p className="mb-4 text-lg font-semibold">Calculs</p>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FIGURES.map(([field, label, hint]) => (
            <div key={field}>
              <label htmlFor={`regle-${field}`} className="label">
                {label}
              </label>
              <input
                id={`regle-${field}`}
                value={figures[field]}
                onChange={(event) =>
                  setFigures((before) => ({ ...before, [field]: event.target.value }))
                }
                inputMode="decimal"
                pattern={PATTERN.decimal}
                maxLength={12}
                required
                autoComplete="off"
                aria-describedby={`regle-${field}-aide`}
                className="input tabular-nums"
              />
              <p id={`regle-${field}-aide`} className="mt-1.5 text-sm text-muted">
                {hint}
              </p>
            </div>
          ))}
        </div>
      </fieldset>

      <ConfirmButton
        title="Enregistrer ces règles ?"
        detail={`Elles s’appliqueront à partir du ${startsOn}. Les vendeurs les voient dès maintenant.`}
        className="btn btn-primary"
      >
        Enregistrer les classes
      </ConfirmButton>
    </form>
  );
}
