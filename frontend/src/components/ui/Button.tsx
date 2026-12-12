"use client";
import { forwardRef } from "react";
import { Dots } from "./Dots";

type Variant = "primary" | "ghost" | "danger" | "surface" | "accent";
const base =
  "relative inline-flex items-center justify-center gap-2 font-bold select-none whitespace-nowrap " +
  "transition-[transform,background,color,border-color] duration-150 " +
  "disabled:opacity-50 disabled:pointer-events-none active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink";
const variants: Record<Variant, string> = {
  primary: "bg-ink text-white hover:bg-ink-2",
  accent: "bg-coral text-ink hover:bg-coral-deep hover:text-white",
  surface: "surface text-ink hover:bg-sunken",
  ghost: "text-ink hover:bg-sunken",
  danger: "bg-coral-deep text-white hover:bg-ink",
};

interface Props extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  loading?: boolean;
  size?: "sm" | "md" | "lg";
}

/** One button, four weights: `primary` (indigo, the default), `accent` (coral, for the single
 * most important action on a screen), `surface` (outlined) and `ghost`. Swaps its label for
 * bouncing dots while `loading`. */
export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { variant = "primary", loading, size = "md", className = "", children, disabled, ...rest },
  ref,
) {
  const sizes = { sm: "h-9 px-3.5 text-sm", md: "h-11 px-5", lg: "h-12 px-6 text-base" }[size];
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      aria-busy={loading}
      className={`${base} ${variants[variant]} ${sizes} rounded-xl ${className}`}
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
