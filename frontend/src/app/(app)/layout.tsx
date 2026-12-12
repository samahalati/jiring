"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Logo } from "@/components/Logo";
import { NotificationBell } from "@/components/NotificationBell";
import { Icon } from "@/components/ui/Icon";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const logout = async () => {
    await fetch("/api/session", { method: "DELETE" });
    router.replace("/login");
    router.refresh();
  };
  return (
    <div className="mx-auto min-h-dvh max-w-3xl px-4 pb-28 pt-4 sm:px-6">
      <header className="mb-6 flex items-center justify-between">
        <Link href="/" aria-label="جیرینگ، صفحه‌ی اصلی" className="block w-32 text-ink transition active:scale-95">
          <Logo still />
        </Link>
        <div className="flex items-center gap-2">
          <NotificationBell />
          <button onClick={logout} aria-label="خروج" className="glass grid size-11 place-items-center rounded-full transition active:scale-90">
            <Icon name="logout" />
          </button>
        </div>
      </header>
      {children}
    </div>
  );
}
