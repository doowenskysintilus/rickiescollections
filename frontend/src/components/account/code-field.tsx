import { Field } from "@/components/ui/form";

/** The six digits of an authenticator app; phones offer the numeric keypad. */
export function CodeField(props: { autoFocus?: boolean }) {
  return (
    <Field
      label="Code à 6 chiffres"
      name="code"
      inputMode="numeric"
      autoComplete="one-time-code"
      pattern="[0-9 ]{6,7}"
      title="Les 6 chiffres affichés par votre application"
      maxLength={7}
      required
      {...props}
    />
  );
}
