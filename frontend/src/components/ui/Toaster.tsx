"use client";
import { useEffect, useState } from "react";
import { onToast } from "@/lib/toast";

/** One transient message at a time (an offline write that has no inline error UI). */
export function Toaster() {
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => onToast(setMsg), []);
  useEffect(() => {
    if (!msg) return;
    const t = setTimeout(() => setMsg(null), 4500);
    return () => clearTimeout(t);
  }, [msg]);
  if (!msg) return null;
  return (
    <div role="status" aria-live="polite" className="animate-pop pointer-events-none fixed inset-x-0 bottom-24 z-[60] mx-auto w-fit max-w-[90vw] rounded-full bg-ink px-5 py-3 text-center text-sm font-semibold text-white shadow-xl">
      {msg}
    </div>
  );
}
