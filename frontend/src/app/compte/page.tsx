import Link from "@/components/ui/link";

import { ChoosePassword } from "@/components/account/choose-password";
import { CodeField } from "@/components/account/code-field";
import { PageHeader } from "@/components/layout/page-header";
import { Field, Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { deleteAccount } from "@/features/account/actions";
import {
  changePassword,
  logout,
  resendVerification,
  updateProfile,
} from "@/features/authentication/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";
import type { Profile } from "@/types/shop";

export const generateMetadata = titled("Mon compte");

export default async function AccountPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const me = await requireUser();
  const { m } = await readParams(searchParams);
  const profile = await api<Profile>("/account/profile");

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={t("Mon compte")}>
        <p className="break-words text-muted">{me.email}</p>
        <form action={logout}>
          <SubmitButton className="btn btn-secondary btn-sm">{t("Se déconnecter")}</SubmitButton>
        </form>
      </PageHeader>
      <Notice code={m} />
      {me.guest && (
        <div className="mb-5">
          <ChoosePassword email={me.email} />
        </div>
      )}
      {!me.email_verified && !me.guest && (
        <form
          action={resendVerification}
          className="card mb-5 flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <p>{t("Votre adresse n’est pas encore confirmée. Ouvrez le lien reçu par courriel.")}</p>
          <SubmitButton className="btn btn-secondary btn-sm">{t("Renvoyer le courriel")}</SubmitButton>
        </form>
      )}

      <div className="cascade space-y-5">
        <Link
          href="/compte/commandes"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">{t("Mes commandes")}</span>
          <span className="lien">{t("Suivre mes achats")}</span>
        </Link>
        <Link
          href="/compte/favoris"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">{t("Mes favoris")}</span>
          <span className="lien">{t("Les produits que vous gardez")}</span>
        </Link>
        <Link
          href="/compte/adresses"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">{t("Mes adresses")}</span>
          <span className="lien">{t("Commander sans tout retaper")}</span>
        </Link>
        <Link
          href="/vendeur"
          className="card flex flex-wrap items-center justify-between gap-3 p-6"
        >
          <span className="titre-section">{t("Espace vendeur")}</span>
          <span className="lien">{t("Gagnez sur chaque vente avec votre lien")}</span>
        </Link>
        {!me.guest && (
          <Link
            href="/compte/securite"
            className="card flex flex-wrap items-center justify-between gap-3 p-6"
          >
            <span className="titre-section">{t("Connexion en deux étapes")}</span>
            <span className="lien">{me.mfa_enabled ? t("Activée") : t("Protéger mon compte")}</span>
          </Link>
        )}
        {profile.ok ? (
          <form action={updateProfile} className="card p-6 sm:p-8">
            <h2 className="titre-section">{t("Profil")}</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <Field
                label={t("Prénom")}
                name="first_name"
                autoComplete="given-name"
                defaultValue={profile.data.first_name}
                key={`prenom-${profile.data.first_name}`}
                required
              />
              <Field
                label={t("Nom")}
                name="last_name"
                autoComplete="family-name"
                defaultValue={profile.data.last_name}
                key={`nom-${profile.data.last_name}`}
                required
              />
              <Field
                label={t("Téléphone")}
                name="phone"
                type="tel"
                autoComplete="tel"
                defaultValue={profile.data.phone ?? ""}
                key={`tel-${profile.data.phone}`}
              />
              <div>
                <label htmlFor="champ-devise" className="label">
                  {t("Devise préférée")}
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
            <SubmitButton className="btn btn-primary mt-6">{t("Enregistrer")}</SubmitButton>
          </form>
        ) : (
          <Notice code={profile.code} />
        )}

        {!me.guest && (
        <form action={changePassword} className="card p-6 sm:p-8">
          <h2 className="titre-section">{t("Mot de passe")}</h2>
          <p className="mt-1 text-sm text-muted">
            {t("Après le changement, vous devrez vous reconnecter sur tous vos appareils.")}
          </p>
          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <PasswordField
              label={t("Mot de passe actuel")}
              name="current_password"
              autoComplete="current-password"
              required
            />
            <PasswordField
              label={t("Nouveau mot de passe")}
              hint={t("12 caractères minimum.")}
              name="new_password"
              autoComplete="new-password"
              minLength={12}
              required
            />
          </div>
          <SubmitButton className="btn btn-secondary mt-6">{t("Changer le mot de passe")}</SubmitButton>
        </form>
        )}

        {/* A team account cannot delete itself: an administrator removes its access first. */}
        {me.permissions.length === 0 && !me.guest && (
          <details className="card p-6 sm:p-8">
            <summary className="titre-section cursor-pointer">{t("Supprimer mon compte")}</summary>
            <ul className="mt-4 max-w-prose list-disc space-y-2 pl-5 text-sm text-muted">
              <li>
                {t("Votre profil, vos adresses, vos favoris, vos avis et votre lien vendeur sont effacés pour toujours.")}
              </li>
              <li>
                {t("Vos commandes sont conservées avec leur adresse de livraison, pour nos obligations fiscales et vos retours.")}
              </li>
              <li>
                {t("La suppression est impossible tant qu’une commande ou un retour est en cours.")}
              </li>
            </ul>
            <form action={deleteAccount} className="mt-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <PasswordField
                  label={t("Mot de passe")}
                  name="password"
                  autoComplete="current-password"
                  required
                />
                {me.mfa_enabled && <CodeField />}
              </div>
              <label className="mt-4 flex min-h-11 items-center gap-3 text-sm font-semibold">
                <input type="checkbox" required className="size-5 shrink-0" />
                {t("Je comprends que cette suppression est définitive")}
              </label>
              <SubmitButton className="btn btn-danger mt-4">
                {t("Supprimer définitivement mon compte")}
              </SubmitButton>
            </form>
          </details>
        )}
      </div>
    </div>
  );
}
