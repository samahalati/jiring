"use client";
import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Logo } from "@/components/Logo";
import { NotificationBell } from "@/components/NotificationBell";
import { OfflineBanner } from "@/components/pwa/OfflineBanner";
import { OfflineSync } from "@/components/pwa/OfflineSync";
import { Icon } from "@/components/ui/Icon";
import { useMe } from "@/lib/api/hooks";
import { faNum } from "@/lib/money";
import { usePending, wipeDeviceData } from "@/lib/offline";
import { disablePush } from "@/lib/push";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const qc = useQueryClient();
  const pending = usePending(useMe().data?.id).length;
  const [wantsOut, setArmed] = useState(false);
  const armed = wantsOut && pending > 0;

  const logout = async () => {
    if (pending && !armed) return setArmed(true); // unsynced expenses would be lost: ask once, in place
    await disablePush().catch(() => {}); // needs the session, so before it is deleted
    await fetch("/api/session", { method: "DELETE" });
    qc.clear();
    await wipeDeviceData(); // the next person on this phone must not see this account's data
    router.replace("/login");
    router.refresh();
  };
  return (
    <div className="mx-auto min-h-dvh max-w-3xl px-4 pb-28 pt-4 sm:px-6">
      <OfflineSync />
      <header className="mb-6 flex items-center justify-between">
        <Link href="/" aria-label="جیرینگ، صفحه‌ی اصلی" className="block w-32 text-ink transition active:scale-95">
          <Logo still />
        </Link>
        <div className="flex items-center gap-2">
          <NotificationBell />
          <button
            onClick={logout}
            aria-label={armed ? `خروج و حذف ${faNum(pending)} هزینه‌ی همگام‌نشده؟` : "خروج"}
            className={`glass grid h-11 place-items-center rounded-full transition active:scale-90 ${armed ? "bg-coral-deep px-4 text-xs font-bold text-white" : "size-11"}`}
          >
            {armed ? `خروج و حذف ${faNum(pending)} هزینه‌ی همگام‌نشده؟` : <Icon name="logout" />}
          </button>
        </div>
      </header>
      <OfflineBanner />
      {children}
    </div>
  );
}
