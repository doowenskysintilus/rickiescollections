import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { recordPayout, removePayout } from "@/features/seller/actions";
import { getT } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { Earnings, Payout } from "@/types/rewards";

export const metadata: Metadata = { title: "Versements" };

interface Account {
  seller_id: number;
  display_name: string;
  email: string;
  is_active: boolean;
  earnings: Earnings[];
  payouts: Payout[];
}

export default async function PayoutsPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("sellers.manage");
  const t = await getT();
  const { m } = await readParams(searchParams);
  const result = await api<{ items: Account[] }>("/admin/payouts");
  if (!result.ok) return <Notice code={result.code} />;
  const today = new Date().toISOString().slice(0, 10);

  return (
    <>
      <PageHeader title="Versements" />
      <Notice code={m} />
      <p className="mb-6 max-w-prose text-sm text-muted">
        Faites le virement vous-même, puis notez-le ici : le site n’envoie pas d’argent. Le solde
        réunit les commissions des ventes payées et les cadeaux pris en argent. Une vente récente
        peut encore être remboursée, ce qui baisse sa commission.
      </p>
      {result.data.items.length === 0 ? (
        <EmptyState
          title="Aucun gain à verser"
          detail="Les vendeurs apparaissent ici après leur première vente payée."
        />
      ) : (
        <ul className="cascade card divide-y divide-line">
          {result.data.items.map((account) => (
            <li key={account.seller_id} className="p-4 sm:p-5">
              <p className="flex flex-wrap items-center gap-2 font-semibold">
                <span className="min-w-0 break-words">{account.display_name}</span>
                {!account.is_active && <span className="badge badge-danger">Suspendu</span>}
              </p>
              <p className="truncate text-sm text-muted">{account.email}</p>

              {account.earnings.map((row) => {
                const money = (value: string) => t.money(value, row.currency);
                const left = Number(row.left);
                const field = (name: string) => `${name}-${account.seller_id}-${row.currency}`;
                return (
                  <div key={row.currency} className="mt-4">
                    <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm tabular-nums sm:grid-cols-4">
                      <div>
                        <dt className="text-muted">Commissions ({row.currency})</dt>
                        <dd>{money(row.commission)}</dd>
                      </div>
                      <div>
                        <dt className="text-muted">Cadeaux en argent</dt>
                        <dd>{money(row.gifts)}</dd>
                      </div>
                      <div>
                        <dt className="text-muted">Déjà versé</dt>
                        <dd>{money(row.paid)}</dd>
                      </div>
                      <div>
                        <dt className="text-muted">{left < 0 ? "Versé en trop" : "À verser"}</dt>
                        <dd className={`text-lg font-bold ${left < 0 ? "text-danger" : ""}`}>
                          {money(String(Math.abs(left)))}
                        </dd>
                      </div>
                    </dl>
                    {left > 0 && (
                      <details className="mt-3 text-sm">
                        <summary className="font-semibold">Noter un versement</summary>
                        {/* Keyed: the suggested amount follows the balance. */}
                        <form
                          key={row.left}
                          action={recordPayout}
                          className="mt-3 flex flex-wrap items-end gap-3"
                        >
                          <input type="hidden" name="seller_id" value={account.seller_id} />
                          <input type="hidden" name="currency" value={row.currency} />
                          <div className="basis-36">
                            <label htmlFor={field("montant")} className="label">
                              Montant ({row.currency})
                            </label>
                            <input
                              id={field("montant")}
                              name="amount"
                              type="number"
                              inputMode="decimal"
                              step="0.01"
                              min="0.01"
                              max={row.left}
                              defaultValue={row.left}
                              required
                              className="input"
                            />
                          </div>
                          <div className="basis-44">
                            <label htmlFor={field("date")} className="label">
                              Date
                            </label>
                            <input
                              id={field("date")}
                              name="paid_on"
                              type="date"
                              defaultValue={today}
                              required
                              className="input"
                            />
                          </div>
                          <div className="min-w-0 flex-1 basis-48">
                            <label htmlFor={field("reference")} className="label">
                              Référence (facultatif)
                            </label>
                            <input
                              id={field("reference")}
                              name="reference"
                              maxLength={100}
                              autoComplete="off"
                              className="input"
                            />
                          </div>
                          <ConfirmButton
                            title={`Noter un versement à ${account.display_name} ?`}
                            detail="À faire une fois le virement envoyé. Le vendeur le verra dans son espace."
                            className="btn btn-primary"
                          >
                            Noter le versement
                          </ConfirmButton>
                        </form>
                      </details>
                    )}
                  </div>
                );
              })}

              {account.payouts.length > 0 && (
                <details className="mt-3 text-sm">
                  <summary className="font-semibold">
                    Versements notés ({account.payouts.length})
                  </summary>
                  <ul className="mt-2 divide-y divide-line tabular-nums">
                    {account.payouts.map((payout) => (
                      <li key={payout.id} className="flex flex-wrap items-center gap-3 py-2">
                        <p className="min-w-0 flex-1 basis-48 break-words">
                          {t.day(payout.paid_on)} : {t.money(payout.amount, payout.currency)}{" "}
                          {payout.currency}
                          {payout.reference && (
                            <span className="text-muted">, {payout.reference}</span>
                          )}
                        </p>
                        <form action={removePayout}>
                          <input type="hidden" name="payout_id" value={payout.id} />
                          <ConfirmButton
                            title="Retirer ce versement ?"
                            detail="Seulement en cas d’erreur de saisie : le montant redevient à verser."
                          >
                            Retirer
                          </ConfirmButton>
                        </form>
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
