"use client";
import { useHydrated } from "@/lib/hydrated";
import Link from "next/link";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { BookingPanel } from "@/components/safar/BookingPanel";
import { ItineraryPanel } from "@/components/safar/ItineraryPanel";
import { PackingPanel } from "@/components/safar/PackingPanel";
import { PollsPanel } from "@/components/safar/PollsPanel";
import { countdown } from "@/components/safar/TripsPanel";
import { TripSheet } from "@/components/safar/TripSheet";
import { Button } from "@/components/ui/Button";
import { Dots } from "@/components/ui/Dots";
import { ErrorState } from "@/components/ui/ErrorState";
import { Icon, type IconName } from "@/components/ui/Icon";
import { InlineConfirm } from "@/components/ui/InlineConfirm";
import { type Member, useDeleteTrip, useMembers, useTrip } from "@/lib/api/hooks";
import { jalali } from "@/lib/jalali";
import { inclusiveDays } from "@/lib/jdate";
import { faNum, formatToman } from "@/lib/money";
import { can } from "@/lib/rbac";

const TABS: { id: string; label: string; icon: IconName }[] = [
  { id: "plan", label: "برنامه", icon: "calendar" },
  { id: "packing", label: "وسایل", icon: "bag" },
  { id: "polls", label: "نظرسنجی", icon: "vote" },
  { id: "booking", label: "رزرو", icon: "ticket" },
];

function Budget({ s, members }: { s: NonNullable<ReturnType<typeof useTrip>["data"]>["summary"]; members: Member[] }) {
  const cap = Math.max(s.budget ?? 0, s.planned, s.actual, 1);
  const pct = (n: number) => `${Math.min(100, (n / cap) * 100)}%`;
  return (
    <div className="surface grid gap-3 rounded-3xl p-4" aria-label="بودجه">
      <div className="flex items-end justify-between">
        <div><p className="text-xs text-ink-soft">خرج‌شده در دفتر</p><p className="display text-2xl">{formatToman(s.actual)}</p></div>
        {s.budget != null && <div className="text-end"><p className="text-xs text-ink-soft">{s.over_budget ? "بیشتر از بودجه" : "باقی‌مانده"}</p><p className={`font-bold ${s.over_budget ? "text-bad" : "text-mint"}`}>{formatToman(Math.abs(s.remaining ?? 0))}</p></div>}
      </div>
      <div className="relative h-3 overflow-hidden rounded-full bg-ink/10" role="img" aria-label={`خرج‌شده ${formatToman(s.actual)} از ${s.budget != null ? formatToman(s.budget) : "بودجه‌ی نامشخص"}`}>
        <div className="absolute inset-y-0 start-0 rounded-full bg-ink/20 transition-[width] duration-500" style={{ width: pct(s.planned) }} />
        <div className={`absolute inset-y-0 start-0 rounded-full transition-[width] duration-500 ${s.over_budget ? "bg-bad" : "bg-brand"}`} style={{ width: pct(s.actual) }} />
      </div>
      <p className="flex flex-wrap gap-x-4 text-xs text-ink-soft"><span>برنامه‌ریزی‌شده: {formatToman(s.planned)}</span>{s.budget != null && <span>بودجه: {formatToman(s.budget)}</span>}</p>
      {s.paid_by.length > 0 && (
        <ul className="flex flex-wrap gap-2 border-t border-line pt-3 text-xs" aria-label="پرداخت‌کننده‌ها">
          {s.paid_by.map((r) => <li key={r.member} className="rounded-full bg-sunken px-3 py-1">{members.find((m) => m.id === r.member)?.display_name ?? "؟"} · <b className="tabular-nums">{formatToman(r.total)}</b></li>)}
        </ul>
      )}
    </div>
  );
}

function TripView() {
  const { id, tripId } = useParams<{ id: string; tripId: string }>();
  const search = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const hydrated = useHydrated();
  const trip = useTrip(id, tripId);
  const remove = useDeleteTrip(id, tripId);
  const [editing, setEditing] = useState(false);
  const members = useMembers(id);
  const tab = TABS.some((t) => t.id === search.get("tab")) ? (search.get("tab") as string) : "plan";

  if (!hydrated || trip.isLoading || members.isLoading) return <div className="grid place-items-center py-24"><Dots /></div>;
  if (!trip.data || !members.data) return <ErrorState message="این سفر پیدا نشد." onRetry={() => trip.refetch()} />;
  const t = trip.data;
  const list = members.data;
  const role = list.find((m) => m.is_me)?.role;
  const canEdit = can(role, "member");
  const c = countdown(t.start_date, t.end_date);

  return (
    <main className="grid grid-cols-[minmax(0,1fr)] gap-5">
      <div>
        <Link href={`/circles/${id}?tab=trips`} className="mb-2 inline-flex items-center gap-1 text-sm text-ink-soft"><Icon name="back" size={16} /> همه‌ی سفرها</Link>
        <h1 className="display text-2xl sm:text-3xl">{t.title}</h1>
        <p className="text-sm text-ink-soft">{t.destination && `${t.destination} · `}{jalali(t.start_date)} تا {jalali(t.end_date)} · {faNum(inclusiveDays(t.start_date, t.end_date))} روز · <span className="font-bold text-brand-deep">{c.text}</span></p>
      </div>
      <Budget s={t.summary} members={list} />
      <div className="flex flex-wrap items-center gap-2">
        <a href={`/api/v1/circles/${id}/trips/${tripId}/calendar.ics`} className="surface inline-flex h-10 items-center gap-1.5 rounded-full px-4 text-sm font-semibold"><Icon name="calendar" size={16} /> افزودن به تقویم</a>
        {canEdit && <Button variant="surface" size="sm" onClick={() => setEditing(true)}><Icon name="edit" size={16} /> ویرایش سفر</Button>}
        {can(role, "admin") && <InlineConfirm icon={<Icon name="trash" size={14} />} label="حذف سفر" confirmLabel="بله، سفر حذف شود" onConfirm={() => remove.mutate(undefined, { onSuccess: () => router.replace(`/circles/${id}?tab=trips`) })} />}
      </div>
      {remove.error && <p role="alert" className="text-sm text-bad">{remove.error.message}</p>}
      {editing && <TripSheet circleId={id} open onClose={() => setEditing(false)} trip={t} />}

      <nav role="tablist" aria-label="بخش‌های سفر" className="surface sticky top-[4.25rem] z-30 grid grid-cols-4 gap-1 rounded-2xl p-1">
        {TABS.map((x) => (
          <button key={x.id} role="tab" aria-label={x.label} aria-selected={tab === x.id} onClick={() => router.replace(`${pathname}?tab=${x.id}`, { scroll: false })}
            className="flex h-11 items-center justify-center gap-1.5 rounded-xl text-sm font-bold text-ink-soft transition hover:text-ink aria-selected:bg-ink aria-selected:text-white">
            <Icon name={x.icon} size={17} /> <span aria-hidden className="truncate">{x.label}</span>
          </button>
        ))}
      </nav>
      <div key={tab} className="animate-rise">
        {tab === "plan" && <ItineraryPanel circleId={id} trip={t} canEdit={canEdit} />}
        {tab === "packing" && <PackingPanel circleId={id} trip={t} members={list} canEdit={canEdit} />}
        {tab === "polls" && <PollsPanel circleId={id} trip={t} members={list} />}
        {tab === "booking" && <BookingPanel circleId={id} trip={t} canEdit={canEdit} />}
      </div>
    </main>
  );
}

export default function TripPage() {
  return <Suspense><TripView /></Suspense>;
}
