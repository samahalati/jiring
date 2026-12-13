"use client";
import { useHydrated } from "@/lib/hydrated";
import { faNum } from "@/lib/money";
import Link from "next/link";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { BalancesPanel } from "@/components/circle/BalancesPanel";
import { ExpenseSheet } from "@/components/circle/ExpenseSheet";
import { ExpensesPanel } from "@/components/circle/ExpensesPanel";
import { MembersPanel } from "@/components/circle/MembersPanel";
import { TodayPanel } from "@/components/circle/TodayPanel";
import { SummaryPanel } from "@/components/circle/SummaryPanel";
import { AshpaziPanel } from "@/components/ashpazi/AshpaziPanel";
import { TripsPanel } from "@/components/safar/TripsPanel";
import { Dots } from "@/components/ui/Dots";
import { Icon, type IconName } from "@/components/ui/Icon";
import { useCircle, useMembers } from "@/lib/api/hooks";
import { can } from "@/lib/rbac";

const TABS: { id: string; label: string; icon: IconName }[] = [
  { id: "today", label: "امروز", icon: "calendar" },
  { id: "expenses", label: "هزینه‌ها", icon: "bills" },
  { id: "balances", label: "تسویه", icon: "wallet" },
  { id: "members", label: "اعضا", icon: "users" },
  { id: "trips", label: "سفر", icon: "trip" },
  { id: "cook", label: "آشپزی", icon: "pot" },
  { id: "summary", label: "آمار", icon: "chart" },
];

function CircleView() {
  const { id } = useParams<{ id: string }>();
  const search = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const payment = search.get("payment");
  const hydrated = useHydrated();
  const circle = useCircle(id);
  const members = useMembers(id);
  const tab = TABS.some((t) => t.id === search.get("tab")) ? (search.get("tab") as string) : "today";
  const setTab = (id: string) => router.replace(`${pathname}?tab=${id}`, { scroll: false }); // tabs live in the URL: shareable, back-button safe
  const [adding, setAdding] = useState(false);

  if (!hydrated || circle.isLoading || members.isLoading) return <div className="grid place-items-center py-24"><Dots /></div>;
  if (!circle.data || !members.data) return <p className="surface rounded-3xl p-8 text-center">این حلقه پیدا نشد.</p>;
  const list = members.data;

  return (
    <main className="grid grid-cols-[minmax(0,1fr)] gap-5">
      <div className="min-w-0">
        <div className="flex items-center justify-between gap-3 text-sm text-ink-soft">
          <Link href="/" className="inline-flex items-center gap-1 hover:text-ink"><Icon name="back" size={16} /> همه‌ی حلقه‌ها</Link>
          <p>{faNum(list.length)} عضو</p>
        </div>
        <h1 className="display truncate text-2xl sm:text-3xl">{circle.data.name}</h1>
      </div>
      {payment && <p role="status" className={`animate-pop rounded-2xl px-4 py-3 text-sm font-semibold ${payment === "success" ? "bg-mint-tint text-mint" : "bg-bad-tint text-bad"}`}>{payment === "success" ? "پرداخت با موفقیت انجام و تسویه ثبت شد." : "پرداخت انجام نشد."}</p>}

      {/* Labelled tabs: a bottom bar under the thumb on phones, a segmented bar on wider screens. */}
      <nav role="tablist" aria-label="بخش‌های حلقه" className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] sm:sticky sm:inset-x-auto sm:bottom-auto sm:top-[4.25rem] sm:rounded-2xl sm:border sm:pb-0">
        <div className="mx-auto grid max-w-3xl grid-cols-[repeat(7,minmax(0,1fr))] sm:gap-1 sm:p-1">
          {TABS.map((t) => (
            <button key={t.id} role="tab" aria-label={t.label} aria-selected={tab === t.id} onClick={() => setTab(t.id)}
              className="relative flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs font-bold text-ink-soft transition-colors hover:text-ink aria-selected:text-ink sm:min-h-11 sm:flex-row sm:gap-1.5 sm:rounded-xl sm:text-sm sm:aria-selected:bg-ink sm:aria-selected:text-white max-sm:aria-selected:after:absolute max-sm:aria-selected:after:inset-x-3 max-sm:aria-selected:after:top-0 max-sm:aria-selected:after:h-0.5 max-sm:aria-selected:after:rounded-full max-sm:aria-selected:after:bg-sun">
              <Icon name={t.icon} size={20} /> <span aria-hidden className="max-w-full truncate px-0.5">{t.label}</span>
            </button>
          ))}
        </div>
      </nav>

      <div key={tab} className="animate-rise">
        {tab === "today" && <TodayPanel circleId={id} members={list} onGo={setTab} />}
        {tab === "expenses" && <ExpensesPanel circleId={id} members={list} />}
        {tab === "balances" && <BalancesPanel circleId={id} members={list} />}
        {tab === "members" && <MembersPanel circleId={id} members={list} />}
        {tab === "cook" && <AshpaziPanel circleId={id} members={list} />}
        {tab === "trips" && <TripsPanel circleId={id} members={list} />}
        {tab === "summary" && <SummaryPanel circleId={id} members={list} />}
      </div>

      {["today", "expenses", "balances", "summary"].includes(tab) && can(list.find((m) => m.is_me)?.role, "member") && (
      <div className="pointer-events-none fixed inset-x-0 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-40 mx-auto flex max-w-3xl px-4 sm:bottom-6 sm:px-6">
        <button onClick={() => setAdding(true)} aria-label="افزودن هزینه"
          className="pointer-events-auto ms-auto inline-flex h-12 items-center gap-2 rounded-xl bg-sun px-4 font-bold text-ink shadow-lg shadow-ink/25 transition hover:bg-bad hover:text-white active:scale-[0.97]">
          <Icon name="plus" size={20} /> هزینه‌ی جدید
        </button>
      </div>
      )}
      {adding && <ExpenseSheet circleId={id} members={list} open onClose={() => setAdding(false)} />}
    </main>
  );
}

export default function CirclePage() {
  return (
    <Suspense>
      <CircleView />
    </Suspense>
  );
}
