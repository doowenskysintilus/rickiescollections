import type { Metadata } from "next";
import Link from "next/link";

import { CodeField } from "@/components/account/code-field";
import { MfaSetup } from "@/components/account/mfa-setup";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { disableMfa } from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";
import { requireUser } from "@/services/session";

export const metadata: Metadata = { title: "Connexion en deux étapes" };

export default async function SecurityPage({ searchParams }: { searchParams: SearchParams }) {
  const me = await requireUser();
  const { m } = await readParams(searchParams);
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Connexion en deux étapes">
        <Link href="/compte" className="lien">
          Retour à mon compte
        </Link>
      </PageHeader>
      <Notice code={m} />
      <section className="card p-6 sm:p-8">
        <p className={`badge ${me.mfa_enabled ? "badge-succes" : "badge-neutre"}`}>
          {me.mfa_enabled ? "Activée" : "Désactivée"}
        </p>
        <p className="mt-4">
          À chaque connexion, un code de votre téléphone s’ajoute au mot de passe. Un mot de passe
          volé ne suffit plus pour entrer dans votre compte.
        </p>
        {me.mfa_enabled ? (
          <form action={disableMfa} className="mt-6">
            <h2 className="titre-section">Désactiver</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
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
  );
}
