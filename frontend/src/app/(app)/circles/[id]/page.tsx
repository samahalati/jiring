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
  if (!circle.data || !members.data) return <p className="glass rounded-3xl p-8 text-center">این حلقه پیدا نشد.</p>;
  const list = members.data;

  return (
    <main className="grid gap-5">
      <div>
        <Link href="/" className="mb-2 inline-flex items-center gap-1 text-sm text-ink-soft"><Icon name="back" size={16} /> همه‌ی حلقه‌ها</Link>
        <h1 className="display reveal text-4xl font-extrabold">{circle.data.name}</h1>
        <p className="text-sm text-ink-soft">{faNum(list.length)} عضو</p>
      </div>
      {payment && <p role="status" className={`animate-pop rounded-2xl px-4 py-3 text-sm font-semibold ${payment === "success" ? "bg-mint/15 text-mint" : "bg-coral/20 text-coral-deep"}`}>{payment === "success" ? "پرداخت با موفقیت انجام و تسویه ثبت شد." : "پرداخت انجام نشد."}</p>}

      <nav role="tablist" className="glass sticky top-2 z-30 grid grid-cols-7 gap-1 rounded-full p-1">
        {TABS.map((t) => (
          <button key={t.id} role="tab" aria-label={t.label} aria-selected={tab === t.id} onClick={() => setTab(t.id)}
            className="flex h-11 items-center justify-center gap-1.5 rounded-full text-sm font-semibold transition aria-selected:bg-ink aria-selected:text-white">
            <Icon name={t.icon} size={17} /> <span className="hidden sm:inline">{t.label}</span>
          </button>
        ))}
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

      {tab !== "trips" && tab !== "cook" && can(list.find((m) => m.is_me)?.role, "member") && (
      <div className="pointer-events-none fixed inset-x-0 bottom-6 z-40 mx-auto flex max-w-3xl px-4 sm:px-6">
        <button onClick={() => setAdding(true)} aria-label="افزودن هزینه"
          className="pointer-events-auto ms-auto grid size-16 place-items-center rounded-full bg-coral text-ink shadow-[0_14px_34px_-8px_rgb(255_79_112/0.8)] transition duration-300 ease-[var(--ease-spring)] hover:rounded-3xl hover:rotate-90 active:scale-90">
          <Icon name="plus" size={28} />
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
