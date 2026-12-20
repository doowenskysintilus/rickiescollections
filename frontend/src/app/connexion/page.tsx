import Link from "@/components/ui/link";

import { LoginForm } from "@/components/account/login-form";
import { AuthShell } from "@/components/layout/auth-shell";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";

export const generateMetadata = titled("Connexion");

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const { m } = await readParams(searchParams);
  return (
    <AuthShell title={t("Connexion")} intro={t("Accédez à votre compte et à votre panier.")}>
      <LoginForm notice={m} />
      <p className="mt-3 text-sm">
        {t("Pas de compte ?")}{" "}
        <Link href="/inscription" className="lien">
          {t("Créer un compte")}
        </Link>
      </p>
    </AuthShell>
  );
}
