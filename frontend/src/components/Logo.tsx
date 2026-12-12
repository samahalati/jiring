import { useId } from "react";
import { LOGO_EN, LOGO_FA } from "./logo-markup";

/** The wordmark: car, road and banknotes live inside the letters. Colour follows `currentColor`. */
export function Logo({ lang = "fa", className = "", still = false }: { lang?: "fa" | "en"; className?: string; still?: boolean }) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const svg = (lang === "fa" ? LOGO_FA : LOGO_EN).replaceAll("__U__", uid);
  return <div role="img" aria-label="جیرینگ" className={`${still ? "logo-still" : ""} ${className}`} dangerouslySetInnerHTML={{ __html: svg }} />;
}
