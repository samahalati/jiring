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
      <label htmlFor={id} className="text-sm font-medium text-ink-soft">
        {label}
      </label>
      <input
        id={id}
        ref={ref}
        aria-invalid={!!error}
        aria-describedby={error || hint ? `${id}-d` : undefined}
        className="h-12 w-full min-w-0 rounded-2xl border border-white/70 bg-white/80 px-4 text-ink outline-none transition focus:border-coral focus:ring-4 focus:ring-coral/25 aria-[invalid=true]:border-coral-deep"
        {...rest}
      />
      {(error || hint) && (
        <p id={`${id}-d`} className={`text-xs ${error ? "text-coral-deep" : "text-ink-soft"}`}>
          {error ?? hint}
        </p>
      )}
    </div>
  );
});
