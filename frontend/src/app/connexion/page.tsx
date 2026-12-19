import type { Metadata } from "next";
import Link from "next/link";

import { LoginForm } from "@/components/account/login-form";
import { AuthShell } from "@/components/layout/auth-shell";
import { readParams, type SearchParams } from "@/lib/params";

export const metadata: Metadata = { title: "Connexion" };

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const { m } = await readParams(searchParams);
  return (
    <AuthShell title="Connexion" intro="Accédez à votre compte et à votre panier.">
      <LoginForm notice={m} />
      <p className="mt-3 text-sm">
        Pas de compte ?{" "}
        <Link href="/inscription" className="lien">
          Créer un compte
        </Link>
      </p>
    </AuthShell>
  );
}
