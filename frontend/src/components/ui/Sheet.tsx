"use client";
import { useEffect } from "react";
import { createPortal } from "react-dom";

/** Bottom sheet on phones, centred dialog on desktop. Esc / backdrop close it. */
export function Sheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  useEffect(() => {
    if (!open) return;
    const opener = document.activeElement as HTMLElement | null;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      opener?.focus?.(); // give focus back to whatever opened the dialog
    };
  }, [open, onClose]);
  if (!open) return null;
  // Portalled to <body>: an animated (transformed) ancestor would otherwise trap the dialog under
  // sticky page chrome such as the tab bar.
  return createPortal(
    <div className="fixed inset-0 z-50 grid items-end sm:place-items-center" role="dialog" aria-modal="true" aria-label={title}>
      <button aria-label="بستن" className="absolute inset-0 bg-ink/40 backdrop-blur-sm" onClick={onClose} />
      <div className="glass animate-rise relative max-h-[92dvh] w-full overflow-y-auto rounded-t-[2rem] p-5 sm:max-w-xl sm:rounded-[2rem] sm:p-7">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="display text-2xl font-extrabold">{title}</h2>
          <button onClick={onClose} aria-label="بستن" className="grid size-9 place-items-center rounded-full hover:bg-white/60">✕</button>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}
