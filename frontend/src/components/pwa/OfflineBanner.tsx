"use client";
import { useMe } from "@/lib/api/hooks";
import { useOnline, usePending } from "@/lib/offline";
import { faNum } from "@/lib/money";

/** One honest line about connectivity and the sync queue; silent when everything is normal. */
export function OfflineBanner() {
  const online = useOnline();
  const pending = usePending(useMe().data?.id);
  const rejected = pending.filter((i) => i.error).length;
  const waiting = pending.length - rejected;
  const text = !online
    ? `آفلاین هستی؛ آنچه می‌بینی آخرین نسخه‌ی ذخیره‌شده است.${waiting ? ` ${faNum(waiting)} تغییر در صف است و با اتصال ثبت می‌شود.` : " هزینه‌ی تازه یا ویرایش در صف می‌ماند و بعداً ثبت می‌شود."}`
    : waiting
      ? `${faNum(waiting)} تغییر در حال همگام‌سازی است…`
      : rejected
        ? `${faNum(rejected)} تغییر به تصمیم تو نیاز دارد یا پذیرفته نشد؛ در برگه‌ی هزینه‌ها ببین.`
        : null;
  if (!text) return null;
  return (
    <p role="status" data-testid="sync-banner" aria-live="polite" className={`animate-pop mb-4 rounded-2xl px-4 py-2.5 text-center text-sm font-semibold ${online && !waiting ? "bg-coral-tint text-coral-deep" : "bg-ink text-white"}`}>
      {text}
    </p>
  );
}
