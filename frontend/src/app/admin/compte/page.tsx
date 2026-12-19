import type { Metadata } from "next";

import { CodeField } from "@/components/account/code-field";
import { MfaSetup } from "@/components/account/mfa-setup";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { changePassword, disableMfa, logout } from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";
import { requireUser } from "@/services/session";

export const metadata: Metadata = { title: "Mon compte" };

/** The team's own account, inside the dashboard: password and two-step sign-in on one page. */
export default async function StaffAccountPage({ searchParams }: { searchParams: SearchParams }) {
  const me = await requireUser();
  const { m } = await readParams(searchParams);

  return (
    <>
      <PageHeader title="Mon compte">
        <p className="break-words text-muted">{me.email}</p>
        <form action={logout}>
          <SubmitButton className="btn btn-secondary btn-sm">Se déconnecter</SubmitButton>
        </form>
      </PageHeader>
      <Notice code={m} />

      <div className="grid gap-5 xl:grid-cols-2">
        <form action={changePassword} className="card p-6 sm:p-8">
          <input type="hidden" name="back" value="/admin/compte" />
          <h2 className="titre-section">Mot de passe</h2>
          <p className="mt-1 text-sm text-muted">
            Après le changement, vous devrez vous reconnecter sur tous vos appareils.
          </p>
          <div className="mt-5 grid gap-4">
            <PasswordField
              label="Mot de passe actuel"
              name="current_password"
              autoComplete="current-password"
              required
            />
            <PasswordField
              label="Nouveau mot de passe"
              hint="12 caractères minimum."
              name="new_password"
              autoComplete="new-password"
              minLength={12}
              required
            />
          </div>
          <SubmitButton className="btn btn-primary mt-6">Changer le mot de passe</SubmitButton>
        </form>

        <section className="card p-6 sm:p-8" aria-labelledby="deux-etapes">
          <div className="flex flex-wrap items-center gap-3">
            <h2 id="deux-etapes" className="titre-section">
              Connexion en deux étapes
            </h2>
            <span className={`badge ${me.mfa_enabled ? "badge-succes" : "badge-neutre"}`}>
              {me.mfa_enabled ? "Activée" : "Désactivée"}
            </span>
          </div>
          <p className="mt-2 text-sm text-muted">
            À chaque connexion, un code de votre téléphone s’ajoute au mot de passe.
          </p>
          {me.mfa_enabled ? (
            <form action={disableMfa} className="mt-5">
              <input type="hidden" name="back" value="/admin/compte" />
              <div className="grid gap-4">
                <PasswordField
                  label="Mot de passe"
                  name="password"
                  autoComplete="current-password"
                  required
                />
                <CodeField />
              </div>
              <SubmitButton className="btn btn-danger mt-6">Désactiver les deux étapes</SubmitButton>
            </form>
          ) : (
            <>
              <p className="mt-3 text-sm text-muted">
                Il vous faut une application d’authentification : Google Authenticator, Microsoft
                Authenticator, 1Password, Bitwarden ou une autre.
              </p>
              <MfaSetup />
            </>
          )}
        </section>
      </div>
    </>
  );
}
