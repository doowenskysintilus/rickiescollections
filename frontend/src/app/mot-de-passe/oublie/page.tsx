import Link from "@/components/ui/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { forgotPassword } from "@/features/authentication/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";

export const generateMetadata = titled("Mot de passe oublié");

export default async function ForgotPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const { m } = await readParams(searchParams);
  return (
    <AuthShell
      title={t("Mot de passe oublié")}
      intro={t("Nous vous envoyons un lien pour en choisir un nouveau.")}
    >
      <Notice code={m} />
      <form action={forgotPassword} className="space-y-4">
        <Field label={t("Courriel")} name="email" type="email" autoComplete="email" required />
        <SubmitButton className="btn btn-primary w-full">{t("Recevoir le lien")}</SubmitButton>
      </form>
      <p className="mt-6 text-sm">
        <Link href="/connexion" className="lien">
          {t("Retour à la connexion")}
        </Link>
      </p>
    </AuthShell>
  );
}
