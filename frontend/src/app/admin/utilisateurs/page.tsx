import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { SearchIcon } from "@/components/ui/icons";
import { Pagination } from "@/components/ui/pagination";
import { SubmitButton } from "@/components/ui/submit-button";
import { updateUser } from "@/features/admin/actions";
import { formatDay } from "@/lib/format";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { AdminUser } from "@/types/shop";

export const metadata: Metadata = { title: "Utilisateurs" };

const PAGE_SIZE = 50;
const ROLES: Record<string, string> = {
  admin: "Administrateur",
  catalog_manager: "Gestionnaire du catalogue",
};

export default async function UsersPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("users.manage");
  const { m, q = "", page = "1" } = await readParams(searchParams);
  const query = new URLSearchParams({ page, ...(q ? { q } : {}) });
  const result = await api<{ items: AdminUser[]; total: number; roles: string[] }>(
    `/admin/users?${query}`,
  );
  if (!result.ok) return <Notice code={result.code} />;
  const { items, total, roles } = result.data;

  return (
    <>
      <PageHeader title="Utilisateurs" count={total} />
      <div className="mb-6 flex flex-wrap justify-end gap-4">
        <form className="flex w-full gap-2 sm:w-96">
          <label htmlFor="recherche" className="sr-only">
            Chercher par courriel
          </label>
          <input
            id="recherche"
            name="q"
            type="search"
            autoComplete="off"
            spellCheck={false}
            defaultValue={q}
            key={q}
            placeholder="Chercher par courriel…"
            className="input"
          />
          <button type="submit" className="btn btn-secondary" aria-label="Rechercher">
            <SearchIcon />
          </button>
        </form>
      </div>
      <Notice code={m} />

      {items.length === 0 ? (
        <EmptyState title="Aucun compte trouvé" detail="Vérifiez le courriel saisi.">
          <Link href="/admin/utilisateurs" className="btn btn-primary">
            Voir tous les comptes
          </Link>
        </EmptyState>
      ) : (
        <ul className="cascade card divide-y divide-line">
          {items.map((user) => (
            <li
              key={user.id}
              className="grid gap-4 p-4 sm:p-5 lg:grid-cols-[1fr_auto_auto] lg:items-center lg:gap-6"
            >
              <div className="flex min-w-0 items-center gap-3">
                <span
                  aria-hidden="true"
                  className="grid size-11 shrink-0 place-items-center rounded-full bg-prune-pale font-bold uppercase text-prune"
                >
                  {(user.name || user.email).slice(0, 1)}
                </span>
                <div className="min-w-0">
                  <p className="flex flex-wrap items-center gap-2 font-semibold">
                    <span className="truncate">{user.name || "Sans nom"}</span>
                    <span className={`badge ${user.is_active ? "badge-succes" : "badge-danger"}`}>
                      {user.is_active ? "Actif" : "Désactivé"}
                    </span>
                  </p>
                  <p className="truncate text-sm text-muted">{user.email}</p>
                  <p className="text-sm text-muted">
                    {user.last_login_at
                      ? `Dernière connexion le ${formatDay(user.last_login_at)}`
                      : "Jamais connecté"}
                  </p>
                </div>
              </div>

              <form action={updateUser} className="flex flex-wrap items-center gap-2">
                <input type="hidden" name="user_id" value={user.id} />
                <fieldset className="contents">
                  <legend className="sr-only">Rôles de {user.email}</legend>
                  {roles.map((role) => (
                    <label
                      key={`${role}-${user.roles.includes(role)}`}
                      className="flex min-h-10 cursor-pointer items-center gap-2 rounded-control border border-line-fort px-3 text-sm font-medium has-checked:border-prune has-checked:bg-prune-pale"
                    >
                      <input
                        type="checkbox"
                        name="roles"
                        value={role}
                        defaultChecked={user.roles.includes(role)}
                        className="size-4"
                      />
                      {ROLES[role] ?? role}
                    </label>
                  ))}
                </fieldset>
                <SubmitButton className="btn btn-secondary btn-sm">
                  Enregistrer les rôles
                </SubmitButton>
              </form>

              <form action={updateUser} className="lg:w-28 lg:text-right">
                <input type="hidden" name="user_id" value={user.id} />
                <input type="hidden" name="is_active" value={String(!user.is_active)} />
                {user.is_active ? (
                  <ConfirmButton
                    title="Désactiver ce compte ?"
                    detail={`${user.email} ne pourra plus se connecter tant que le compte n’est pas réactivé.`}
                  >
                    Désactiver
                  </ConfirmButton>
                ) : (
                  <SubmitButton className="btn btn-secondary btn-sm">Réactiver</SubmitButton>
                )}
              </form>
            </li>
          ))}
        </ul>
      )}
      <Pagination
        path="/admin/utilisateurs"
        params={q ? { q, page } : { page }}
        total={total}
        pageSize={PAGE_SIZE}
      />
    </>
  );
}
