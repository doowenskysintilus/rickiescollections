import { useT } from "#i18n";
import { AlertIcon, CheckIcon } from "@/components/ui/icons";
import { isSuccess, message } from "@/lib/messages";

export function Field({
  label,
  hint,
  id,
  ...input
}: { label: string; hint?: string } & React.ComponentProps<"input">) {
  const fieldId = id ?? `champ-${input.name}`;
  return (
    <div>
      <label htmlFor={fieldId} className="label">
        {label}
      </label>
      <input
        id={fieldId}
        className="input"
        aria-describedby={hint ? `${fieldId}-aide` : undefined}
        spellCheck={input.type === "email" ? false : undefined}
        {...input}
      />
      {hint && (
        <p id={`${fieldId}-aide`} className="mt-1.5 text-sm text-muted">
          {hint}
        </p>
      )}
    </div>
  );
}

export function Notice({ code }: { code?: string }) {
  const t = useT();
  const french = message(code);
  if (!french) return null;
  const text = t.text(french);
  const success = isSuccess(code);
  const Icon = success ? CheckIcon : AlertIcon;
  return (
    <p
      role={success ? "status" : "alert"}
      className={`entree mb-6 flex items-start gap-3 rounded-control px-4 py-3 text-sm font-medium ${
        success ? "bg-succes-pale text-succes" : "bg-danger-pale text-danger"
      }`}
    >
      <Icon />
      <span>{text}</span>
    </p>
  );
}
