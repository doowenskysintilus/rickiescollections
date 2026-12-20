import { useT } from "#i18n";
import { SubmitButton } from "@/components/ui/submit-button";
import { forgotPassword } from "@/features/authentication/actions";

/** Shown to someone who bought without an account: the e-mailed link turns it into one. */
export function ChoosePassword({ email }: { email: string }) {
  const t = useT();
  return (
    <form action={forgotPassword} className="card p-6 text-left">
      <h2 className="titre-section">{t("Gardez l’accès à votre commande")}</h2>
      <p className="mt-2 break-words text-sm text-muted">
        {t("Choisissez un mot de passe pour suivre vos colis et demander un retour. Nous envoyons un lien à {0}.", email)}
      </p>
      <input type="hidden" name="email" value={email} />
      <SubmitButton className="btn btn-secondary mt-4">{t("Recevoir le lien")}</SubmitButton>
    </form>
  );
}
