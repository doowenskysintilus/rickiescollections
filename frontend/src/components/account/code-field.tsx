import { useT } from "#i18n";
import { Field } from "@/components/ui/form";

/** The six digits of an authenticator app; phones offer the numeric keypad. */
export function CodeField(props: { autoFocus?: boolean }) {
  const t = useT();
  return (
    <Field
      label={t("Code à 6 chiffres")}
      name="code"
      inputMode="numeric"
      autoComplete="one-time-code"
      pattern="[0-9 ]{6,7}"
      title={t("Les 6 chiffres affichés par votre application")}
      maxLength={7}
      required
      {...props}
    />
  );
}
