"use client";
import { forwardRef, useId } from "react";

interface Props extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  error?: string | null;
}

export const Field = forwardRef<HTMLInputElement, Props>(function Field({ label, hint, error, className = "", ...rest }, ref) {
  const id = useId();
  return (
    <div className={`grid min-w-0 gap-1.5 ${className}`}>
      <label htmlFor={id} className="text-sm font-bold text-ink">
        {label}
      </label>
      <input
        id={id}
        ref={ref}
        aria-invalid={!!error}
        aria-describedby={error || hint ? `${id}-d` : undefined}
        className="h-12 w-full min-w-0 rounded-xl border border-line bg-white px-4 text-ink outline-none transition placeholder:text-ink-soft/60 hover:border-ink-soft/50 focus:border-ink focus:ring-4 focus:ring-ink/10 aria-[invalid=true]:border-bad"
        {...rest}
      />
      {(error || hint) && (
        <p id={`${id}-d`} role={error ? "alert" : undefined} className={`text-xs ${error ? "text-bad" : "text-ink-soft"}`}>
          {error ?? hint}
        </p>
      )}
    </div>
  );
});
