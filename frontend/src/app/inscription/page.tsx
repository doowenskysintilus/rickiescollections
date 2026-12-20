import Link from "@/components/ui/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Field, Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { register } from "@/features/authentication/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";

export const generateMetadata = titled("Créer un compte");

export default async function RegisterPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const { m } = await readParams(searchParams);
  return (
    <AuthShell title={t("Créer un compte")} intro={t("Quelques informations suffisent.")}>
      <Notice code={m} />
      <form action={register} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Prénom")} name="first_name" autoComplete="given-name" required />
          <Field label={t("Nom")} name="last_name" autoComplete="family-name" required />
        </div>
        <Field label={t("Courriel")} name="email" type="email" autoComplete="email" required />
        <PasswordField
          label={t("Mot de passe")}
          hint={t("12 caractères minimum.")}
          name="password"
          autoComplete="new-password"
          minLength={12}
          required
        />
        <SubmitButton className="btn btn-primary w-full">{t("Créer mon compte")}</SubmitButton>
      </form>
      <p className="mt-6 text-sm">
        {t("Déjà un compte ?")}{" "}
        <Link href="/connexion" className="lien">
          {t("Se connecter")}
        </Link>
      </p>
    </AuthShell>
  );
}
