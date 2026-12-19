import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Field, Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import {
  changePassword,
  logout,
  resendVerification,
  updateProfile,
} from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";
import type { Profile } from "@/types/shop";

export const metadata: Metadata = { title: "Mon compte" };

export default async function AccountPage({ searchParams }: { searchParams: SearchParams }) {
  const me = await requireUser();
  const { m } = await readParams(searchParams);
  const profile = await api<Profile>("/account/profile");

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Mon compte">
        <p className="break-words text-muted">{me.email}</p>
        <form action={logout}>
          <SubmitButton className="btn btn-secondary btn-sm">Se déconnecter</SubmitButton>
        </form>
      </PageHeader>
      <Notice code={m} />
      {!me.email_verified && (
        <form
          action={resendVerification}
          className="card mb-5 flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <p>Votre adresse n’est pas encore confirmée. Ouvrez le lien reçu par courriel.</p>
          <SubmitButton className="btn btn-secondary btn-sm">Renvoyer le courriel</SubmitButton>
        </form>
      )}

      <div className="cascade space-y-5">
        <Link
          href="/compte/commandes"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">Mes commandes</span>
          <span className="lien">Suivre mes achats</span>
        </Link>
        <Link
          href="/compte/favoris"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">Mes favoris</span>
          <span className="lien">Les produits que vous gardez</span>
        </Link>
        <Link
          href="/vendeur"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">Espace vendeur</span>
          <span className="lien">Gagnez sur chaque vente avec votre lien</span>
        </Link>
        <Link
          href="/compte/securite"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">Connexion en deux étapes</span>
          <span className="lien">{me.mfa_enabled ? "Activée" : "Protéger mon compte"}</span>
        </Link>
        {profile.ok ? (
          <form action={updateProfile} className="card p-6 sm:p-8">
            <h2 className="titre-section">Profil</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <Field
                label="Prénom"
                name="first_name"
                autoComplete="given-name"
                defaultValue={profile.data.first_name}
                key={`prenom-${profile.data.first_name}`}
                required
              />
              <Field
                label="Nom"
                name="last_name"
                autoComplete="family-name"
                defaultValue={profile.data.last_name}
                key={`nom-${profile.data.last_name}`}
                required
              />
              <Field
                label="Téléphone"
                name="phone"
                type="tel"
                autoComplete="tel"
                defaultValue={profile.data.phone ?? ""}
                key={`tel-${profile.data.phone}`}
              />
              <div>
                <label htmlFor="champ-devise" className="label">
                  Devise préférée
                </label>
                <select
                  id="champ-devise"
                  name="preferred_currency"
                  className="input"
                  defaultValue={profile.data.preferred_currency}
                  key={profile.data.preferred_currency}
                >
                  <option value="CAD">CAD</option>
                  <option value="USD">USD</option>
                </select>
              </div>
            </div>
            <SubmitButton className="btn btn-primary mt-6">Enregistrer</SubmitButton>
          </form>
        ) : (
          <Notice code={profile.code} />
        )}

        <form action={changePassword} className="card p-6 sm:p-8">
          <h2 className="titre-section">Mot de passe</h2>
          <p className="mt-1 text-sm text-muted">
            Après le changement, vous devrez vous reconnecter sur tous vos appareils.
          </p>
          <div className="mt-5 grid gap-4 sm:grid-cols-2">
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
          <SubmitButton className="btn btn-secondary mt-6">Changer le mot de passe</SubmitButton>
        </form>
      </div>
    </div>
  );
}
