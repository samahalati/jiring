"use client";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";

type InstallEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };
const DISMISS = "jiring-install-dismissed";

/** "Add to home screen": Chrome/Edge expose a prompt; iOS Safari has none, so we explain the gesture. */
export function InstallCard() {
  const [ev, setEv] = useState<InstallEvent | null>(null);
  const [ios, setIos] = useState(false);
  const [hidden, setHidden] = useState(true);
  useEffect(() => {
    const standalone = window.matchMedia("(display-mode: standalone)").matches || (navigator as { standalone?: boolean }).standalone;
    setHidden(!!standalone || localStorage.getItem(DISMISS) === "1");
    setIos(/iphone|ipad|ipod/i.test(navigator.userAgent));
    const onPrompt = (e: Event) => { e.preventDefault(); setEv(e as InstallEvent); };
    window.addEventListener("beforeinstallprompt", onPrompt);
    return () => window.removeEventListener("beforeinstallprompt", onPrompt);
  }, []);
  if (hidden || (!ev && !ios)) return null;
  const dismiss = () => { localStorage.setItem(DISMISS, "1"); setHidden(true); };
  return (
    <section className="glass animate-pop flex items-center gap-3 rounded-3xl p-4" aria-label="نصب برنامه">
      <p className="flex-1 text-sm"><b>جیرینگ را نصب کن.</b> {ev ? "مثل یک برنامه باز می‌شود و بدون اینترنت هم هزینه ثبت می‌کند." : "در سافاری: دکمه‌ی اشتراک‌گذاری ← «Add to Home Screen»."}</p>
      {ev && <Button size="sm" onClick={() => void ev.prompt().then(() => setEv(null))}>نصب</Button>}
      <button onClick={dismiss} aria-label="بعداً" className="grid size-8 place-items-center rounded-full text-ink-soft hover:bg-white/60">✕</button>
    </section>
  );
}
