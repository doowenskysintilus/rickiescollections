"use client";

import { useFormStatus } from "react-dom";

/** Submit button that shows the request is running and blocks double submission. */
export function SubmitButton({
  children,
  className = "btn btn-primary",
  disabled,
  ...props
}: React.ComponentProps<"button">) {
  const { pending } = useFormStatus();
  return (
    <button
      {...props}
      type="submit"
      className={className}
      disabled={disabled || pending}
      aria-busy={pending}
    >
      {pending && (
        <span
          aria-hidden="true"
          className="size-4 shrink-0 animate-spin rounded-full border-2 border-current border-r-transparent"
        />
      )}
      {children}
    </button>
  );
}
