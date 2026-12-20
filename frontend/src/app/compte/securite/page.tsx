import Link from "@/components/ui/link";

import { CodeField } from "@/components/account/code-field";
import { MfaSetup } from "@/components/account/mfa-setup";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { disableMfa } from "@/features/authentication/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { requireUser } from "@/services/session";

export const generateMetadata = titled("Connexion en deux étapes");

export default async function SecurityPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const me = await requireUser();
  const { m } = await readParams(searchParams);
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={t("Connexion en deux étapes")}>
        <Link href="/compte" className="lien">
          {t("Retour à mon compte")}
        </Link>
      </PageHeader>
      <Notice code={m} />
      <section className="card p-6 sm:p-8">
        <p className={`badge ${me.mfa_enabled ? "badge-succes" : "badge-neutre"}`}>
          {me.mfa_enabled ? t("Activée") : t("Désactivée")}
        </p>
        <p className="mt-4">
          {t("À chaque connexion, un code de votre téléphone s’ajoute au mot de passe. Un mot de passe volé ne suffit plus pour entrer dans votre compte.")}
        </p>
        {me.mfa_enabled ? (
          <form action={disableMfa} className="mt-6">
            <h2 className="titre-section">{t("Désactiver")}</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <PasswordField
                label={t("Mot de passe")}
                name="password"
                autoComplete="current-password"
                required
              />
              <CodeField />
            </div>
            <SubmitButton className="btn btn-danger mt-6">{t("Désactiver les deux étapes")}</SubmitButton>
          </form>
        ) : (
          <>
            <p className="mt-3 text-sm text-muted">
              {t("Il vous faut une application d’authentification : Google Authenticator, Microsoft Authenticator, 1Password, Bitwarden ou une autre.")}
            </p>
            <MfaSetup />
          </>
        )}
      </section>
    </div>
  );
}
