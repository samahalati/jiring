"use client";
import { forwardRef } from "react";
import { Dots } from "./Dots";

type Variant = "primary" | "ghost" | "danger" | "glass";
const base =
  "relative inline-flex items-center justify-center gap-2 font-semibold select-none whitespace-nowrap " +
  "transition-[border-radius,transform,background,box-shadow] duration-300 ease-[var(--ease-spring)] " +
  "disabled:opacity-60 disabled:pointer-events-none active:scale-[0.96] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink";
const variants: Record<Variant, string> = {
  primary: "bg-coral text-ink shadow-[0_8px_24px_-8px_rgb(255_79_112/0.7)] hover:bg-coral-deep hover:text-white",
  glass: "glass text-ink hover:bg-white/80",
  ghost: "text-ink hover:bg-white/50",
  danger: "bg-ink text-white hover:bg-ink-soft",
};

interface Props extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  loading?: boolean;
  size?: "sm" | "md" | "lg";
}

/** Morphing button: the corner radius animates from pill to rounded-square on hover, and swaps its
 * label for bouncing dots while `loading`. */
export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { variant = "primary", loading, size = "md", className = "", children, disabled, ...rest },
  ref,
) {
  const sizes = { sm: "h-9 px-4 text-sm", md: "h-11 px-6", lg: "h-14 px-8 text-lg" }[size];
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      aria-busy={loading}
      className={`${base} ${variants[variant]} ${sizes} rounded-full hover:rounded-2xl ${className}`}
      {...rest}
    >
      <span className={`inline-flex items-center gap-2 ${loading ? "invisible" : ""}`}>{children}</span>
      {loading && (
        <span className="absolute inset-0 grid place-items-center">
          <Dots />
        </span>
      )}
    </button>
  );
});
