import { useT } from "#i18n";
import { LoginForm } from "@/components/account/login-form";
import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { continueAsGuest } from "@/features/authentication/actions";

/** Before the address: an e-mail is enough to buy. */
export function GuestCheckout({ currency, email }: { currency: string; email?: string }) {
  const t = useT();
  return (
    <div className="grid items-start gap-6 md:grid-cols-2">
      <section aria-labelledby="sans-compte" className="card p-5 sm:p-6">
        <h2 id="sans-compte" className="titre-section">
          {t("Commander sans compte")}
        </h2>
        <p className="mb-5 mt-2 text-sm text-muted">
          {t("Votre courriel suffit. Il sert à vous envoyer la confirmation et le suivi du colis.")}
        </p>
        <form action={continueAsGuest} className="space-y-4">
          <input type="hidden" name="currency" value={currency} />
          <Field
            id="courriel-invite"
            label={t("Courriel")}
            name="email"
            type="email"
            autoComplete="email"
            defaultValue={email}
            required
          />
          <SubmitButton className="btn btn-primary w-full">{t("Continuer")}</SubmitButton>
        </form>
      </section>
      <section aria-labelledby="avec-compte" className="card p-5 sm:p-6">
        <h2 id="avec-compte" className="titre-section mb-5">
          {t("J’ai déjà un compte")}
        </h2>
        <LoginForm checkout={currency} />
      </section>
    </div>
  );
}
