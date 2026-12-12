"use client";
import { useEffect, useState } from "react";

/** Two-step action without a modal: the first press arms it ("sure?" in place), the second does it.
 * Disarms itself after 4 s. Replaces blocking `confirm()` dialogs. */
export function InlineConfirm({ label, confirmLabel, onConfirm, icon }: { label: string; confirmLabel: string; onConfirm: () => void; icon?: React.ReactNode }) {
  const [armed, setArmed] = useState(false);
  useEffect(() => {
    if (!armed) return;
    const t = setTimeout(() => setArmed(false), 4000);
    return () => clearTimeout(t);
  }, [armed]);
  return (
    <button
      onClick={() => (armed ? onConfirm() : setArmed(true))}
      aria-live="polite"
      className={`mt-2 inline-flex items-center gap-1.5 self-start rounded-full px-3 py-1.5 text-xs font-semibold transition ${armed ? "bg-coral-deep text-white" : "text-coral-deep hover:bg-white/60"}`}
    >
      {icon} {armed ? confirmLabel : label}
    </button>
  );
}
