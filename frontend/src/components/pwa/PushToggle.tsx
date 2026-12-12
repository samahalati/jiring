"use client";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { currentSubscription, disablePush, enablePush, pushConfig, pushSupported } from "@/lib/push";

/** Per-device opt-in. Hidden when the server has no push provider or the browser can't do it. */
export function PushToggle() {
  const cfg = useQuery({ queryKey: ["push-config"], queryFn: pushConfig, staleTime: 3600_000 });
  const [on, setOn] = useState(false);
  const [state, setState] = useState<"idle" | "busy" | "denied" | "error">("idle");
  useEffect(() => {
    if (pushSupported()) void currentSubscription().then((s) => setOn(!!s)).catch(() => undefined);
  }, []);
  if (!cfg.data?.enabled || !pushSupported()) return null;

  async function toggle() {
    setState("busy");
    try {
      if (on) { await disablePush(); setOn(false); setState("idle"); }
      else if ((await enablePush(cfg.data!.public_key)) === "on") { setOn(true); setState("idle"); }
      else setState("denied");
    } catch { setState("error"); }
  }
  return (
    <div className="border-t border-white/60 px-3 pb-2 pt-3 text-sm">
      <button role="switch" aria-checked={on} disabled={state === "busy"} onClick={toggle} className="flex w-full items-center justify-between gap-3 font-semibold">
        <span>اعلان روی این دستگاه</span>
        <span aria-hidden className={`h-6 w-11 rounded-full p-0.5 transition ${on ? "bg-mint" : "bg-ink/20"}`}><span className={`block size-5 rounded-full bg-white transition ${on ? "-translate-x-5" : ""}`} /></span>
      </button>
      {state === "denied" && <p role="alert" className="mt-1 text-xs text-coral-deep">اجازه‌ی اعلان در تنظیمات مرورگر بسته است.</p>}
      {state === "error" && <p role="alert" className="mt-1 text-xs text-coral-deep">فعال‌سازی انجام نشد؛ دوباره تلاش کن.</p>}
    </div>
  );
}
